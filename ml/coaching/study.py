"""Persistent single-game branches and one-way coaching lessons."""
import hashlib
import json
import logging
import threading
import time
import os
import re
from concurrent.futures import ThreadPoolExecutor, as_completed

import chess
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AnalyzedMove, Game, GameAnalysis
from app.study_models import CoachPosition, StudyLine
from ml.coaching import evidence, llm, prompts, coach_chain
from ml.coaching.learner import owner_colour
from ml.coaching.move_facts import describe_move
from ml.coaching.service import CoachError

log = logging.getLogger(__name__)
worker_lock = threading.Lock()
workers = set()
processed = {}
attempts = {}
build_lock = threading.Lock()
COACHED_LABELS = {"good", "inaccuracy", "mistake", "miss", "blunder", "great", "brilliant", "tricky"}


def coached_plies(analysis_id):
    from sqlalchemy import func
    return select(AnalyzedMove.ply).where(AnalyzedMove.analysis_id == analysis_id,
                                         func.lower(AnalyzedMove.label).in_(COACHED_LABELS))


def line_key(root, moves, kind):
    return hashlib.sha256(json.dumps([root, moves, kind], separators=(",", ":")).encode()).hexdigest()


def add_line(db, analysis_id, root, moves, kind, title):
    key = line_key(root, moves, kind)
    # Serialize writers for this analysis. Locking reads also see the latest
    # committed row under MySQL's repeatable-read isolation.
    db.execute(select(GameAnalysis.id).where(GameAnalysis.id == analysis_id).with_for_update())
    existing = db.scalar(select(StudyLine).where(StudyLine.analysis_id == analysis_id,
                         StudyLine.line_key == key).with_for_update())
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
    """Short, board-derived fallback while the model is unavailable."""
    board = chess.Board(move.fen_before)
    played = chess.Move.from_uci(move.uci)
    facts = describe_move(board, played)
    side = facts.get("side", getattr(move, "colour", "side")).capitalize()
    played_text = f"{side} moves the {facts.get('piece', 'piece')} from {facts.get('from', '?')} to {facts.get('to', '?')} with {move.san}."
    if reply:
        played_text += f" A suggested future continuation starts {reply['san'][0]}."
    if best and best["uci"][0] != move.uci:
        alternative = describe_move(board, chess.Move.from_uci(best["uci"][0]))
        best_text = f"Stockfish prefers {best['san'][0]} compared to {move.san}."
        if alternative.get("checkmate"):
            best_text += " It delivers checkmate."
        elif alternative.get("gives_check"):
            best_text += " It gives check."
        elif alternative.get("captures"):
            best_text += f" It captures a {alternative['captures']}."
    elif best:
        best_text = f"The engine also chooses {move.san} as its top move."
        if len(best["san"]) > 1:
            best_text += f" The suggested line continues {best['san'][1]}."
    else:
        best_text = "No verified alternative is available."
    if move.label.lower() in ("brilliant", "great", "tricky"):
        return [{"title": f"Why this {move.label.lower()} move stands out", "body": played_text, "line_id": None},
                {"title": "What it creates", "body": best_text, "line_id": None}]
    return [{"title": "What went wrong" if move.label.lower() == "blunder" else "What could be better",
             "body": played_text, "line_id": None},
            {"title": "What to play instead", "body": best_text, "line_id": None}]


def build_positions(db, analysis_id):
    """Create verified lines and immediate explanations for every eligible move."""
    with build_lock:
        moves = list(db.scalars(select(AnalyzedMove).where(AnalyzedMove.analysis_id == analysis_id)
                                .order_by(AnalyzedMove.ply)))
        for move in moves:
            if move.label.lower() not in COACHED_LABELS:
                continue
            if db.scalar(select(CoachPosition).where(CoachPosition.analysis_id == analysis_id,
                         CoachPosition.ply == move.ply).with_for_update()):
                continue
            raw_reply = move.after_lines or []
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
        db.flush()


def infer_explanation(move, learner_colour):
    """Produce cited candidate inferences from the completed engine position."""
    facts = evidence.position_evidence(move, rich=True)
    facts["learner_colour"] = learner_colour
    inferences, model = coach_chain.infer("review", prompts.review_data(facts))
    return inferences, model, facts


def preserve_review_context(first, second, facts):
    """Keep the recorded mover and a supported reply visible after formatting."""
    colour = (facts.get("colour") or "").title()
    san = facts.get("move")
    def contains_move(text, move):
        return bool(move and re.search(r"(?<![A-Za-z0-9])" + re.escape(move) + r"(?![A-Za-z0-9])", text))
    combined = first + " " + second
    if san and not contains_move(combined, san):
        first = f"{colour} played {san}. " + first
    elif san and colour and colour.lower() not in combined.lower():
        if contains_move(first, san):
            first = first.replace(san, f"{colour}'s {san}", 1)
        else:
            second = second.replace(san, f"{colour}'s {san}", 1)
    reply = facts.get("reply") or {}
    replies = reply.get("san") or []
    if replies and not contains_move(first + " " + second, replies[0]):
        side = "White" if chess.Board(facts["after_fen"]).turn else "Black"
        second += f" {side} can reply with {replies[0]}."
    return first, second


def format_explanation(payload):
    if not payload:
        return None
    inferences, model, facts = payload
    from ml.coaching.exploration import plain_coach_text
    try:
        text, _ = coach_chain.present("review", inferences)
        data = coach_chain.parse_object(text)
        if not all(isinstance(data.get(k), str) and 0 < len(data[k]) <= 300 for k in ("wrong", "better")):
            return None
        first = prompts.future_wording(plain_coach_text(data["wrong"], ""), facts)
        second = prompts.future_wording(plain_coach_text(data["better"], ""), facts)
        first, second = preserve_review_context(first, second, facts)
        return first, second, model
    except (llm.CoachUnavailable, ValueError, KeyError, TypeError) as exc:
        log.warning("Coach formatting failed (%s)", type(exc).__name__)
        return None


def generate_explanation(move, learner_colour):
    """Sequential retry path for a saved review position."""
    try:
        return format_explanation(infer_explanation(move, learner_colour))
    except (llm.CoachUnavailable, ValueError, KeyError, TypeError) as exc:
        log.warning("Coach inference failed (%s)", type(exc).__name__)
        return None


def apply_explanation(position, move, result):
    if not result or not result[0] or not result[1]:
        return False
    first, second, model = result
    steps = [dict(s) for s in position.steps]
    if move.label.lower() in ("brilliant", "great", "tricky"):
        steps[0]["title"] = f"Why this {move.label.lower()} move stands out"
        steps[1]["title"] = "What it creates"
    elif move.label.lower() == "good":
        steps[0]["title"] = "Why this move works"
        steps[1]["title"] = "What it creates"
    steps[0]["body"], steps[1]["body"] = first, second
    position.steps, position.model = steps, model
    return True


def refine_position(analysis_id, finished_at, bind, ply, strict=False, progress=None):
    with Session(bind) as db:
        run = db.get(GameAnalysis, analysis_id)
        if not run or run.finished_at != finished_at or not (
            run.status == "complete" or (strict and run.status == "running" and run.settings.get("phase") == "coaching")
        ):
            return
        move = db.get(AnalyzedMove, (analysis_id, ply))
        game = db.get(Game, run.game_id)
        colour = owner_colour(db, game) if game else None
    try:
        payload = infer_explanation(move, colour)
        if progress:
            progress.finish_inference()
        result = format_explanation(payload)
        if result and progress:
            progress.finish_coach()
    except (llm.CoachUnavailable, ValueError, KeyError, TypeError):
        return
    if not result:
        return
    with Session(bind) as db:
        run = db.scalar(select(GameAnalysis).where(GameAnalysis.id == analysis_id).with_for_update())
        if not run or run.finished_at != finished_at or not (
            run.status == "complete" or (strict and run.status == "running" and run.settings.get("phase") == "coaching")
        ):
            return
        position = db.get(CoachPosition, (analysis_id, ply))
        if position and apply_explanation(position, move, result):
            db.commit()


def refine(analysis_id, finished_at, bind, strict=False, progress=None):
    """Generate saved explanations concurrently. Verified lines remain engine-owned."""
    try:
        with Session(bind) as db:
            plies = list(db.scalars(select(CoachPosition.ply).where(
                CoachPosition.analysis_id == analysis_id, CoachPosition.model == "board-rules",
                CoachPosition.ply.in_(coached_plies(analysis_id)))))
        if strict:
            workers_count = max(1, min(16, int(os.environ.get("GAMBIT_COACH_WORKERS", "8"))))
            with ThreadPoolExecutor(max_workers=workers_count, thread_name_prefix="saved-coach") as pool:
                futures = {pool.submit(refine_position, analysis_id, finished_at, bind, ply, True, progress): ply for ply in plies}
                for future in as_completed(futures):
                    try:
                        future.result()
                    except Exception:
                        log.exception("Coach generation failed for analysis %s ply %s", analysis_id, futures[future])
        else:
            for ply in plies:
                refine_position(analysis_id, finished_at, bind, ply)
    except Exception:
        log.exception("Coach explanation worker failed")
    finally:
        if not strict:
            retry = False
            with worker_lock:
                workers.discard((analysis_id, finished_at))
                # Retry unfinished positions on later review polls. Completed runs
                # do not need another worker for this analysis revision.
                try:
                    with Session(bind) as db:
                        pending = db.scalar(select(CoachPosition.ply).where(
                            CoachPosition.analysis_id == analysis_id, CoachPosition.model == "board-rules",
                            CoachPosition.ply.in_(coached_plies(analysis_id))).limit(1))
                    processed[(analysis_id, finished_at)] = time.monotonic() + 120 if pending is not None else float("inf")
                except Exception:
                    processed[(analysis_id, finished_at)] = time.monotonic() + 120
                key = (analysis_id, finished_at)
                retry = processed[key] != float("inf") and attempts.get(key, 0) < 3
            if retry:
                timer = threading.Timer(121, schedule, args=(analysis_id, finished_at, bind))
                timer.daemon = True
                timer.start()

def schedule(analysis_id, finished_at, bind):
    with worker_lock:
        key = (analysis_id, finished_at)
        if key in workers or time.monotonic() < processed.get(key, 0):
            return
        workers.add(key)
        attempts[key] = attempts.get(key, 0) + 1
    threading.Thread(target=refine, args=(analysis_id, finished_at, bind), daemon=True).start()
