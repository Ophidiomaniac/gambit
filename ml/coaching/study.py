"""Persistent single-game branches and one-way coaching lessons."""
import hashlib
import json
import logging
import threading

import chess
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AnalyzedMove, GameAnalysis
from app.study_models import CoachPosition, StudyLine
from ml.coaching import evidence, llm, prompts
from ml.coaching.move_facts import describe_move
from ml.coaching.service import CoachError

log = logging.getLogger(__name__)
worker_lock = threading.Lock()
workers = set()
processed = set()
build_lock = threading.Lock()
ERRORS = {"good", "inaccuracy", "mistake", "miss", "blunder"}


def line_key(root, moves, kind):
    return hashlib.sha256(json.dumps([root, moves, kind], separators=(",", ":")).encode()).hexdigest()


def add_line(db, analysis_id, root, moves, kind, title):
    key = line_key(root, moves, kind)
    existing = db.scalar(select(StudyLine).where(StudyLine.analysis_id == analysis_id, StudyLine.line_key == key))
    if existing:
        return existing
    row = StudyLine(analysis_id=analysis_id, root_ply=root, line_key=key, kind=kind,
                    moves=moves, title=title[:120])
    db.add(row)
    db.flush()
    return row


def line_data(row):
    return {k: getattr(row, k) for k in ("id", "root_ply", "kind", "moves", "title", "annotations")}


def save_line(db, analysis_id, root, moves, title, annotations=None):
    run = db.get(GameAnalysis, analysis_id)
    if not run or run.status != "complete":
        raise CoachError(404, "Completed analysis not found")
    move = db.get(AnalyzedMove, (analysis_id, root + 1))
    if move:
        fen = move.fen_before
    else:
        last = db.get(AnalyzedMove, (analysis_id, root))
        if not last:
            raise CoachError(404, "Branch root not found")
        fen = last.fen_after
    valid = evidence.variation(fen, moves, limit=200)
    if not moves or len(valid["uci"]) != len(moves):
        raise CoachError(422, "The entire branch must be legal")
    row = add_line(db, analysis_id, root, moves, "user", title or "Exploration")
    if annotations:
        board = chess.Board(fen)
        by_ply = {a.get("ply"): a for a in annotations if isinstance(a, dict)}
        verified = []
        for ply, uci in enumerate(moves, 1):
            board.push_uci(uci)
            item = by_ply.get(ply)
            if not item or item.get("uci") != uci or not isinstance(item.get("body"), str):
                continue
            lines = [evidence.variation(board.fen(), line.get("uci", []), limit=8)
                     for line in item.get("lines", [])[:3] if isinstance(line, dict)]
            verified.append({"ply": ply, "uci": uci, "body": item["body"][:1800],
                             "model": str(item.get("model", "board-rules"))[:128],
                             "lines": [{"uci": l["uci"], "san": l["san"]} for l in lines]})
        previous = {a["ply"]: a for a in (row.annotations or []) if "ply" in a}
        previous.update({a["ply"]: a for a in verified})
        row.annotations = [previous[p] for p in sorted(previous)]
    db.commit()
    return line_data(row)


def fallback_steps(move, reply, best):
    played = chess.Board(move.fen_before)
    played_move = chess.Move.from_uci(move.uci)
    facts = describe_move(played, played_move)
    played_text = f"The played move {move.san} moved the {facts['piece']} from {facts['from']} to {facts['to']}."
    if reply:
        played_text += f" The engine continuation starts {reply['san'][0]}."
        first = chess.Board(move.fen_after)
        response = chess.Move.from_uci(reply["uci"][0])
        rf = describe_move(first, response)
        if rf.get("captures"):
            played_text += f" This captures a {rf['captures']}."
        elif rf.get("gives_check"):
            played_text += " This gives check."
        played_text += " Play through the line to see the consequences."
    else:
        played_text += " No verified opponent continuation is stored for this position."
    best_text = "No verified alternative is stored."
    if best:
        best_move = chess.Move.from_uci(best["uci"][0])
        bf = describe_move(played, best_move)
        best_text = f"Stockfish prefers {best['san'][0]}, moving the {bf['piece']} from {bf['from']} to {bf['to']}."
        if bf.get("checkmate"):
            best_text += " It delivers checkmate immediately."
        elif bf.get("captures"):
            best_text += f" It captures a {bf['captures']}."
        elif bf.get("gives_check"):
            best_text += " It gives check."
        else:
            best_text += " Compare its continuation with the played move to see how the position changes."
    return [{"title": "What went wrong" if move.label.lower() == "blunder" else "What could be better", "body": played_text, "line_id": None},
            {"title": "What to play instead", "body": best_text, "line_id": None}]


def build_positions(db, analysis_id):
    """Create verified lines and immediate explanations for every eligible move."""
    with build_lock:
        moves = list(db.scalars(select(AnalyzedMove).where(AnalyzedMove.analysis_id == analysis_id)
                                .order_by(AnalyzedMove.ply)))
        by_ply = {m.ply: m for m in moves}
        for move in moves:
            if move.forced or move.label.lower() not in ERRORS:
                continue
            if db.get(CoachPosition, (analysis_id, move.ply)):
                continue
            following = by_ply.get(move.ply + 1)
            raw_reply = (move.after_lines or (following.lines if following else []))
            reply = evidence.variation(move.fen_after, raw_reply[0].get("uci", [])) if raw_reply else None
            if reply and not reply["uci"]:
                reply = None
            best = evidence.variation(move.fen_before, move.lines[0].get("uci", [])) if move.lines else None
            if best and not best["uci"]:
                best = None
            steps = fallback_steps(move, reply, best)
            punishment = add_line(db, analysis_id, move.ply - 1, [move.uci] + (reply["uci"] if reply else []),
                                  "coach_played", f"{move.move_number}. {move.san} · played line")
            steps[0]["line_id"] = punishment.id
            if best:
                alternative = add_line(db, analysis_id, move.ply - 1, best["uci"], "coach_best",
                                       f"{move.move_number}. {best['san'][0]} · engine line")
                steps[1]["line_id"] = alternative.id
            db.add(CoachPosition(analysis_id=analysis_id, ply=move.ply, steps=steps, model="board-rules"))
        db.commit()


def refine(analysis_id, finished_at, bind):
    """Enrich cached explanations sequentially. Verified lines remain engine-owned."""
    try:
        with Session(bind) as db:
            plies = list(db.scalars(select(CoachPosition.ply).where(
                CoachPosition.analysis_id == analysis_id, CoachPosition.model == "board-rules")))
        for ply in plies:
            with Session(bind) as db:
                run = db.get(GameAnalysis, analysis_id)
                if not run or run.status != "complete" or run.finished_at != finished_at:
                    return
                move = db.get(AnalyzedMove, (analysis_id, ply))
                following = db.get(AnalyzedMove, (analysis_id, ply + 1))
                facts = evidence.position_evidence(move, following, rich=True)
            prompt = prompts.messages(facts, [], "Return a JSON object with exactly two string fields: "
                "wrong (why the played move is worse and how the opponent can respond) and "
                "better (why the top engine move helps). No markdown. Refer only to supplied legal lines.")
            try:
                text, model = llm.complete(prompt, reasoning_budget=1024, max_tokens=2048)
                start, end = text.find("{"), text.rfind("}")
                data = json.loads(text[start:end + 1]) if start >= 0 else {}
                if not all(isinstance(data.get(k), str) and 0 < len(data[k]) <= 1800 for k in ("wrong", "better")):
                    continue
                with Session(bind) as db:
                    run = db.scalar(select(GameAnalysis).where(GameAnalysis.id == analysis_id).with_for_update())
                    if not run or run.status != "complete" or run.finished_at != finished_at:
                        return
                    position = db.get(CoachPosition, (analysis_id, ply))
                    if not position:
                        continue
                    steps = [dict(s) for s in position.steps]
                    from ml.coaching.exploration import plain_coach_text
                    steps[0]["body"] = plain_coach_text(data["wrong"], steps[0]["body"])
                    steps[1]["body"] = plain_coach_text(data["better"], steps[1]["body"])
                    position.steps, position.model = steps, model
                    db.commit()
            except (llm.CoachUnavailable, ValueError, KeyError, TypeError):
                continue
    except Exception:
        log.exception("Coach explanation worker failed")
    finally:
        with worker_lock:
            workers.discard((analysis_id, finished_at))
            processed.add((analysis_id, finished_at))


def schedule(analysis_id, finished_at, bind):
    with worker_lock:
        key = (analysis_id, finished_at)
        if key in workers or key in processed:
            return
        workers.add(key)
    threading.Thread(target=refine, args=(analysis_id, finished_at, bind), daemon=True).start()
