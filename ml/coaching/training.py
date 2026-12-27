"""Interactive practice drawn from the owner's saved analyses."""
import math
import random
import os

import chess
import chess.engine
from ml.endgames import syzygy
from sqlalchemy import select

from app.models import Activity, AnalyzedMove, Game, GameAnalysis
from app.study_models import RatingEvent
from ml.coaching import evidence, ratings
from ml.coaching.learner import ERRORS, owner_colour
from ml.coaching.move_facts import describe_move
from ml.coaching.service import CoachError


PRACTICE_EVENT_KINDS = ("game_puzzle_solved", "coach_practice")


def solved_positions(events):
    return {(event.details.get("analysis_id"), event.details.get("ply")) for event in events
            if event.kind == "game_puzzle_solved" or event.details.get("correct")}


def eligible(move):
    if move.forced or move.label.lower() not in ERRORS or not move.lines:
        return False
    for line in move.lines[:3]:
        variation = evidence.variation(move.fen_before, line.get("uci", []), limit=1)
        if variation["uci"]:
            return variation["uci"][0] != move.uci
    return False


def pool(db, tag=None, excluded=()):
    previous = {a.details.get("source_key"): set(a.details.get("solved_plies", []))
                for a in db.scalars(select(Activity).where(Activity.kind == "archived_game"))}
    runs = db.scalars(select(GameAnalysis).where(GameAnalysis.status == "complete"))
    for run in runs:
        game = db.get(Game, run.game_id)
        colour = owner_colour(db, game) if game else None
        if not colour:
            continue
        for move in db.scalars(select(AnalyzedMove).where(AnalyzedMove.analysis_id == run.id,
                                                         AnalyzedMove.colour == colour)):
            if move.ply in previous.get(game.source_key, set()) or (run.id, move.ply) in excluded or not eligible(move):
                continue
            facts = evidence.position_evidence(move)
            if tag and tag not in facts["tags"]:
                continue
            yield run, game, move, facts


def exercises(db, tag=None):
    solved = solved_positions(db.scalars(select(Activity).where(Activity.kind.in_(PRACTICE_EVENT_KINDS))))
    items = [{"analysis_id": r.id, "game_id": g.id, "ply": m.ply, "fen": m.fen_before,
              "colour": m.colour, "label": m.label, "played_uci": m.uci, "tags": f["tags"],
              "players": g.white + " vs " + g.black} for r, g, m, f in pool(db, tag, excluded=solved)]
    for item in items:
        previous = db.scalar(select(AnalyzedMove).where(AnalyzedMove.analysis_id == item["analysis_id"],
                                                        AnalyzedMove.ply == item["ply"] - 1))
        item["last_uci"] = previous.uci if previous else None
    random.SystemRandom().shuffle(items)
    return items


def rating_update(db, move, correct, attempt):
    key = "practice:" + attempt
    if db.scalar(select(Activity.id).where(Activity.event_key == key)):
        return
    db.add(Activity(event_key="practice:" + attempt, kind="coach_practice", count=1,
                    details={"analysis_id": move.analysis_id, "ply": move.ply, "correct": correct}))


def examine_choice(board, chosen):
    """Evaluate an unlisted move and return a legal opponent continuation."""
    after = board.copy()
    after.push(chosen)
    if after.is_game_over():
        return None, []
    try:
        with chess.engine.SimpleEngine.popen_uci(os.environ.get("STOCKFISH_PATH", "/usr/games/stockfish"),
                                                timeout=10) as engine:
            engine.configure(syzygy.engine_options(engine, {"Threads": 1, "Hash": 32}, after))
            info = engine.analyse(after, chess.engine.Limit(time=.35, depth=15))
        score = info["score"].white()
        pv = [m.uci() for m in info.get("pv", [])[:6]]
        return score, evidence.variation(after.fen(), pv)["san"]
    except (OSError, chess.engine.EngineError, TimeoutError, KeyError):
        return None, []


def choice_explanation(chosen_facts, best_facts, correct, punishment):
    if correct:
        explanation = f"{chosen_facts['san']} is a top or closely rated engine choice."
        explanation += f" {chosen_facts['san']} moves the {chosen_facts['piece']} from {chosen_facts['from']} to {chosen_facts['to']}."
        return explanation
    explanation = f"Stockfish prefers {best_facts['san']} compared to {chosen_facts['san']}."
    if best_facts.get("checkmate"):
        explanation += " The preferred move delivers checkmate."
    elif best_facts.get("captures"):
        explanation += f" The preferred move captures a {best_facts['captures']}."
    elif best_facts.get("gives_check"):
        explanation += " The preferred move gives check."
    else:
        explanation += f" {best_facts['san']} moves the {best_facts['piece']} from {best_facts['from']} to {best_facts['to']}."
    if punishment:
        explanation += f" The opponent can reply {punishment[1]}."
    return explanation


def answer(db, analysis_id, ply, uci, attempt):
    entry = next(((m, f) for r, _, m, f in pool(db) if r.id == analysis_id and m.ply == ply), None)
    if not entry:
        raise CoachError(404, "Practice position not found")
    move, facts = entry
    board = chess.Board(move.fen_before)
    try:
        chosen = chess.Move.from_uci(uci)
    except ValueError as exc:
        raise CoachError(422, "Invalid move") from exc
    if chosen not in board.legal_moves:
        raise CoachError(422, "Move is not legal")
    best = facts["lines"][0]
    correct = uci == best["uci"][0]
    known = next((line for line in facts["lines"] if line["uci"][0] == uci), None)
    if known and best["cp"] is not None and known["cp"] is not None:
        correct = correct or abs(best["cp"] - known["cp"]) <= 35
    punishment, punishment_uci = [], []
    if not correct:
        score, replies = examine_choice(board, chosen)
        if replies:
            punishment = [board.san(chosen)] + replies
            after = board.copy()
            after.push(chosen)
            for san in replies:
                reply = after.parse_san(san)
                punishment_uci.append(reply.uci())
                after.push(reply)
            punishment_uci.insert(0, uci)
        if score is not None and best["cp"] is not None and score.score() is not None:
            loss = (best["cp"] - score.score()) * (1 if board.turn else -1)
            correct = loss <= 35
    chosen_facts = describe_move(board, chosen)
    best_facts = describe_move(board, chess.Move.from_uci(best["uci"][0]))
    explanation = choice_explanation(chosen_facts, best_facts, True, []) if correct else ""
    rating_update(db, move, correct, attempt)
    if correct:
        key = f"game-puzzle-solved:{analysis_id}:{ply}"
        if not db.scalar(select(Activity.id).where(Activity.event_key == key)):
            db.add(Activity(event_key=key, kind="game_puzzle_solved", count=1,
                            details={"analysis_id": analysis_id, "ply": ply}))
    db.commit()
    if not correct:
        return {"correct": False, "explanation": ""}
    return {"correct": True, "best": best["san"][0], "line": best["san"], "punishment": [],
            "best_uci": best["uci"], "punishment_uci": [], "explanation": explanation}
