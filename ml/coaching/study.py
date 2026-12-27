"""Persistent single-game branches and one-way coaching lessons."""
import hashlib
import json
import logging
import threading
import time
import os
from concurrent.futures import ThreadPoolExecutor, as_completed

import chess
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AnalyzedMove, Game, GameAnalysis
from app.study_models import CoachPosition, StudyLine
from ml.coaching import evidence, llm, prompts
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


def fallback_steps(move, reply, best, actual_next=None):
    played = chess.Board(move.fen_before)
    played_move = chess.Move.from_uci(move.uci)
    facts = describe_move(played, played_move)
    played_text = f"The played move {move.san} moved the {facts['piece']} from {facts['from']} to {facts['to']}."
    if actual_next and actual_next.fen_before == move.fen_after:
        actual_board = chess.Board(move.fen_after)
        actual = chess.Move.from_uci(actual_next.uci)
        if actual in actual_board.legal_moves:
            played_text += f" In the recorded game, {actual_next.colour} actually replied {actual_board.san(actual)}."
    if reply:
        played_text += f" One suggested future continuation starts {reply['san'][0]}."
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
        from ml.coaching.exploration import move_description

        best_move = chess.Move.from_uci(best["uci"][0])
        comparison = f"Stockfish prefers {best['san'][0]} compared to {move.san}. " if best_move != played_move else ""
        best_text = comparison + move_description(played, best_move)
        if move.label.lower() in ("brilliant", "great", "tricky") and best_move == played_move:
            line_board = played.copy(stack=False)
            line_board.push(played_move)
            pv = best.get("uci", [])
            if len(pv) >= 3:
                reply_move = chess.Move.from_uci(pv[1])
                follow_move = chess.Move.from_uci(pv[2])
                if reply_move in line_board.legal_moves:
                    reply_san = line_board.san(reply_move)
                    captures_offer = line_board.is_capture(reply_move) and reply_move.to_square == played_move.to_square
                    line_board.push(reply_move)
                    if follow_move in line_board.legal_moves:
                        follow_san = line_board.san(follow_move)
                        if captures_offer:
                            best_text += f" If {reply_san} accepts the offered piece, the engine line answers with {follow_san}."
                            if line_board.gives_check(follow_move):
                                best_text += " That reply comes with check."
                        else:
                            best_text += f" The engine's strongest continuation after {move.san} is {reply_san}, followed by {follow_san}."
    if move.label.lower() in ("brilliant", "great", "tricky"):
        from ml.coaching.exploration import move_description
        played_text = move_description(played, played_move) + " " + played_text
        return [{"title": f"Why this {move.label.lower()} move stands out", "body": played_text, "line_id": None},
                {"title": "What it creates", "body": best_text, "line_id": None}]
    return [{"title": "What went wrong" if move.label.lower() == "blunder" else "What could be better", "body": played_text, "line_id": None},
            {"title": "What to play instead", "body": best_text, "line_id": None}]


def build_positions(db, analysis_id):
    """Create verified lines and immediate explanations for every eligible move."""
    with build_lock:
        moves = list(db.scalars(select(AnalyzedMove).where(AnalyzedMove.analysis_id == analysis_id)
                                .order_by(AnalyzedMove.ply)))
        by_ply = {m.ply: m for m in moves}
        for move in moves:
            if move.label.lower() not in COACHED_LABELS:
                continue
            if db.scalar(select(CoachPosition).where(CoachPosition.analysis_id == analysis_id,
                         CoachPosition.ply == move.ply).with_for_update()):
                continue
            following = by_ply.get(move.ply + 1)
            raw_reply = (move.after_lines or (following.lines if following else []))
            reply = evidence.variation(move.fen_after, raw_reply[0].get("uci", [])) if raw_reply else None
            if reply and not reply["uci"]:
                reply = None
            best = evidence.variation(move.fen_before, move.lines[0].get("uci", [])) if move.lines else None
            if best and not best["uci"]:
                best = None
            steps = fallback_steps(move, reply, best, following)
            punishment = add_line(db, analysis_id, move.ply - 1, [move.uci] + (reply["uci"] if reply else []),
                                  "coach_played", f"{move.move_number}. {move.san} · played line")
            steps[0]["line_id"] = punishment.id
            if best:
                alternative = add_line(db, analysis_id, move.ply - 1, best["uci"], "coach_best",
                                       f"{move.move_number}. {best['san'][0]} · engine line")
                steps[1]["line_id"] = alternative.id
            db.add(CoachPosition(analysis_id=analysis_id, ply=move.ply, steps=steps, model="board-rules"))
        db.flush()


def generate_explanation(move, following, learner_colour):
    """Generate a coach response from a completed engine result, without a database connection."""
    facts = evidence.position_evidence(move, following, rich=True)
    facts["learner_colour"] = learner_colour
    if move.label.lower() in ("brilliant", "great", "tricky"):
        question = (f"This move was classified {move.label}. Return a JSON object with exactly two string fields. "
            "wrong should explain what makes the played move strong, surprising, or difficult to meet, with "
            "the concrete chess idea behind the classification. better should explain what the move creates "
            "or threatens and why the opponent's strongest response matters. Do not invent a sacrifice, "
            "combination, or threat. If the evidence does not establish why it stands out, say what the "
            "supplied lines do show. No markdown. Refer only to supplied legal lines.")
    elif move.label.lower() == "good":
        question = ("Return a JSON object with exactly two string fields. wrong should explain why the played "
            "move works in this position, including whether it is forced or standard opening play. better should "
            "explain the resulting idea and what to watch for in the verified continuation. "
            "Do not invent a mistake or a sacrifice. No markdown. Refer only to supplied legal lines.")
    else:
        question = ("Return a JSON object with exactly two string fields: wrong (why the played move is worse "
            "and how the opponent can respond) and better (what the top move achieves, why it matters "
            "compared to the played move, and one idea to recognise next time). No markdown. Refer only to supplied legal lines.")
    from ml.coaching.exploration import plain_coach_text
    prompt = prompts.messages(facts, [], question)
    try:
        text, model = llm.complete(prompt, reasoning_budget=1024, max_tokens=2048, visible_limit=4000)
        start, end = text.find("{"), text.rfind("}")
        data = json.loads(text[start:end + 1]) if start >= 0 else {}
        if not all(isinstance(data.get(k), str) and 0 < len(data[k]) <= 1800 for k in ("wrong", "better")):
            return None
        return (plain_coach_text(data["wrong"], ""), plain_coach_text(data["better"], ""), model)
    except (llm.CoachUnavailable, ValueError, KeyError, TypeError) as exc:
        log.warning("Coach generation failed (%s)", type(exc).__name__)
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


def refine_position(analysis_id, finished_at, bind, ply, strict=False):
    with Session(bind) as db:
        run = db.get(GameAnalysis, analysis_id)
        if not run or run.finished_at != finished_at or not (
            run.status == "complete" or (strict and run.status == "running" and run.settings.get("phase") == "coaching")
        ):
            return
        move = db.get(AnalyzedMove, (analysis_id, ply))
        following = db.get(AnalyzedMove, (analysis_id, ply + 1))
        game = db.get(Game, run.game_id)
        colour = owner_colour(db, game) if game else None
    result = generate_explanation(move, following, colour)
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


def refine(analysis_id, finished_at, bind, strict=False):
    """Generate saved explanations concurrently. Verified lines remain engine-owned."""
    try:
        with Session(bind) as db:
            plies = list(db.scalars(select(CoachPosition.ply).where(
                CoachPosition.analysis_id == analysis_id, CoachPosition.model == "board-rules",
                CoachPosition.ply.in_(coached_plies(analysis_id)))))
        if strict:
            workers_count = max(1, min(16, int(os.environ.get("GAMBIT_COACH_WORKERS", "8"))))
            with ThreadPoolExecutor(max_workers=workers_count, thread_name_prefix="saved-coach") as pool:
                futures = {pool.submit(refine_position, analysis_id, finished_at, bind, ply, True): ply for ply in plies}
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
