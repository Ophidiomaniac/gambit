"""Stockfish audits for authored teaching lines, cached in the application database."""
import argparse
import hashlib
import json
import logging
import threading
from functools import lru_cache

import chess
import chess.engine
from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError

from app.models import Activity
from ml.endgames import engine

REVISION = "stockfish-depth12-v2"
DEPTH = 12
THRESHOLD = 100
_lock = threading.Lock()
_running = set()
_failed = set()
_worker = threading.Semaphore(1)
log = logging.getLogger(__name__)


def lines(kind, ident):
    if kind == "concept" and ident == "self-analysis-masterclass":
        from ml.learning.self_analysis_lines import LINES
        return [(fen, tuple(line.split())) for fen, _, main, alt in LINES.values() for line in (main, alt)]
    if kind == "opening":
        from ml.openings.course import BY_ID
        from ml.openings.details import DETAILS
        lesson = BY_ID[ident]
        return [(chess.STARTING_FEN, tuple(line.split())) for line in
                lesson.lines + DETAILS[ident][3] + DETAILS[ident][4]]
    if kind == "concept" and ident == "strong-moves-masterclass":
        from ml.learning.calculation_masterclass_lines import LINES
        return [(fen, tuple(line.split())) for fen, main, alt in LINES.values() for line in (main, alt)]
    if kind == "concept" and ident == "exchange-workshop":
        from ml.learning.exchange_data import MODULES
        from ml.learning.exchange_workshop import positions
        return [(positions(setup, "")[0]["fen"], tuple(line.split()))
                for _, cases in MODULES for _, setup, main, alt, *_ in cases for line in (main, alt)]
    if kind == "concept":
        from ml.learning.catalog import BY_ID
        from ml.learning.drills import EXTRA
        from ml.learning.courses import compiled
        examples = BY_ID[ident].examples + tuple(EXTRA.get(ident, ()))
        result = []
        for example in examples:
            fen, _, moves = compiled(example)
            board, sans = chess.Board(fen), []
            for uci in moves:
                move = chess.Move.from_uci(uci)
                sans.append(board.san(move))
                board.push(move)
            result.append((fen, tuple(sans)))
        return result
    raise ValueError("Unsupported audit kind")


def cache_key(kind, ident):
    payload = json.dumps([REVISION, kind, ident, lines(kind, ident)], separators=(",", ":"))
    return "line-audit:" + hashlib.sha256(payload.encode()).hexdigest()[:48]


def status(db, kind, ident):
    if kind == "endgame":
        return "live", []
    key = cache_key(kind, ident)
    row = db.scalar(select(Activity).where(Activity.event_key == key))
    if row:
        return "ready", row.details.get("warnings", [])
    with _lock:
        return ("pending" if key in _running else "unavailable" if key in _failed else "idle"), []


@lru_cache(maxsize=8192)
def check_move(fen, uci):
    board = chess.Board(fen)
    move = chess.Move.from_uci(uci)
    if move not in board.legal_moves:
        raise ValueError("Illegal teaching move")
    side = board.turn
    limit = chess.engine.Limit(depth=DEPTH)
    with engine.session() as sf:
        best = sf.analyse(board, limit)
        best_move = best["pv"][0]
        if best_move == move:
            return board.san(move), board.san(best_move), 0
        played = sf.analyse(board, limit, root_moves=[move])
    a = best["score"].pov(side).score(mate_score=10000)
    b = played["score"].pov(side).score(mate_score=10000)
    return board.san(move), board.san(best_move), max(0, a - b)


def audit(kind, ident):
    warnings, checks = [], []
    seen = set()
    for number, (fen, sans) in enumerate(lines(kind, ident), 1):
        board = chess.Board(fen)
        for ply, san in enumerate(sans, 1):
            move = board.parse_san(san)
            key = (board.fen(), move.uci())
            if key not in seen:
                played, best, loss = check_move(*key)
                record = {"line": number, "ply": ply, "played": played, "alternative": best,
                          "loss": loss, "fen": board.fen(), "side": "white" if board.turn else "black",
                          "move_number": board.fullmove_number}
                checks.append(record)
                if loss >= THRESHOLD:
                    warnings.append(record)
                seen.add(key)
            board.push(move)
    return {"warnings": warnings, "checks": checks}


def evidence(db, kind, ident):
    key = cache_key(kind, ident)
    row = db.scalar(select(Activity).where(Activity.event_key == key))
    return row.details.get("checks", []) if row else []


def ensure(bind, kind, ident):
    with Session(bind) as db:
        key = cache_key(kind, ident)
        if db.scalar(select(Activity.id).where(Activity.event_key == key)):
            return
    with _worker:
        result = audit(kind, ident)
    with Session(bind) as db:
        if not db.scalar(select(Activity.id).where(Activity.event_key == key)):
            db.add(Activity(event_key=key, kind="course_line_audit", count=1,
                            details={"depth": DEPTH, **result}))
            db.commit()


def _run(bind, kind, ident, key):
    try:
        ensure(bind, kind, ident)
    except (OSError, TimeoutError, chess.engine.EngineError, SQLAlchemyError, ValueError, KeyError, IndexError) as exc:
        log.warning("Line audit failed for %s/%s: %s", kind, ident, type(exc).__name__)
        with _lock:
            _failed.add(key)
    finally:
        with _lock:
            _running.discard(key)


def schedule(tasks, db, kind, ident, retry=False):
    if kind == "endgame":
        return
    key = cache_key(kind, ident)
    if db.scalar(select(Activity.id).where(Activity.event_key == key)):
        return
    with _lock:
        if retry:
            _failed.discard(key)
        if key in _running or key in _failed:
            return
        _running.add(key)
    tasks.add_task(_run, db.get_bind(), kind, ident, key)


def main():
    from app.database import engine as database
    from ml.openings.course import BY_ID as openings
    from ml.learning.catalog import BY_ID as concepts
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kind", choices=("all", "opening", "concept"), default="all")
    parser.add_argument("--lesson")
    args = parser.parse_args()
    catalogs = {"opening": openings, "concept": concepts}
    targets = [(kind, ident) for kind, catalog in catalogs.items() if args.kind in ("all", kind)
               for ident in catalog if not args.lesson or ident == args.lesson]
    if not targets:
        parser.error("No matching lessons")
    bind = database()
    for kind, ident in targets:
        ensure(bind, kind, ident)
        print(kind, ident, "checked", flush=True)


if __name__ == "__main__":
    main()


def advice(db, kind, ident, board, move):
    """Explain a flagged scripted move without changing the teaching line."""
    if move not in board.legal_moves:
        return ""
    from ml.curriculum.screened import comparison
    screened = comparison(kind, ident, board, move)
    if screened:
        return screened
    _, warnings = status(db, kind, ident)
    fen, san = board.fen(), board.san(move)
    match = next((w for w in warnings if w["fen"] == fen and w["played"] == san), None)
    if not match:
        return ""
    return (f" Stockfish prefers {match['alternative']} for {match['side'].title()} here. "
            f"{san} is shown as part of this example.")
