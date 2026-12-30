"""Prepare deterministic review observations outside the request path."""
from concurrent.futures import ThreadPoolExecutor
import logging
import os

from ml.coaching import board_lesson

VERSION = 21
_log = logging.getLogger(__name__)
_pool = ThreadPoolExecutor(max_workers=max(1, min(8, int(os.environ.get(
    "GAMBIT_BOARD_INSIGHT_WORKERS", "4")))), thread_name_prefix="board-insight")


def prepare(move, learner_colour, rating=None, cancellation=None):
    if cancellation:
        cancellation.check()
    if move.colour != learner_colour:
        response = (getattr(move, "after_lines", None) or [{}])[0]
        alternative = ((getattr(move, "lines", None) or [{}])[0].get("uci") or [None])[0]
        steps = board_lesson.quick_lesson(move.fen_before, move.uci, getattr(move, "unmoved", None),
                                          getattr(move, "label", None), response.get("uci", []), alternative, response.get("mate"))
        human_available = False
    else:
        lines = []
        human_available = False
        if rating is not None:
            try:
                from ml.human import maia
                from ml.coaching import human_steps
                for elo, title in ((2600, "a high-rated player"),
                                   (rating, "a player near your rating")):
                    options = maia.predict(move.fen_before, elo, elo, count=1)["moves"]
                    if options:
                        lines.append((title, human_steps.continuation(move.fen_before, options[0]["uci"], elo)))
                human_available = bool(lines)
            except Exception:
                _log.exception("Optional Maia lines unavailable for ply %s", move.ply)
        steps = board_lesson.build_lesson(move, lines)
    if cancellation:
        cancellation.check()
    return board_lesson.normalize_coach_data(
        {"steps": steps, "use_llm": False, "human_available": human_available})


def submit(move, learner_colour, rating, cancellation):
    return _pool.submit(prepare, move, learner_colour, rating, cancellation)

def snapshot(move):
    from types import SimpleNamespace
    return SimpleNamespace(**{key: getattr(move, key) for key in (
        "ply", "fen_before", "fen_after", "san", "uci", "colour", "move_number",
        "before_score", "after_score", "lines", "after_lines", "label", "cp_loss", "forced")})


def prepare_missing(db, run_id, progress=None, cancellation=None):
    """Prepare older saved analyses without rerunning Stockfish."""
    from concurrent.futures import as_completed
    from sqlalchemy import select, delete
    from app.models import AnalyzedMove, GameAnalysis, Game
    from app.study_models import BoardObservation
    from ml.coaching import study, human_steps
    from ml.coaching.learner import owner_colour
    from ml.human import maia

    run = db.get(GameAnalysis, run_id)
    game = db.get(Game, run.game_id)
    colour = owner_colour(db, game)
    from app.reviews import parse_game
    from ml.coaching.piece_activity import unmoved_positions
    initial, played = parse_game(game.pgn)
    unmoved_by_ply = unmoved_positions(initial, played)
    existing = set(db.scalars(select(BoardObservation.ply).where(
        BoardObservation.analysis_id == run_id, BoardObservation.version == VERSION)))
    moves = [snapshot(m) for m in db.scalars(select(AnalyzedMove).where(
        AnalyzedMove.analysis_id == run_id)) if m.ply not in existing
        and m.label.lower() in study.COACHED_LABELS]
    if not moves:
        return
    rating = human_steps.current_rating(db) if colour and maia.status()["available"] else None
    futures = {}
    for move in moves:
        move.unmoved = unmoved_by_ply[move.ply - 1] if 0 < move.ply <= len(unmoved_by_ply) else None
        if cancellation:
            cancellation.check()
        if progress:
            progress.queue_insight()
        futures[submit(move, colour, rating, cancellation)] = move.ply
    for future in as_completed(futures):
        if cancellation:
            cancellation.check()
        data = future.result()
        ply = futures[future]
        db.execute(delete(BoardObservation).where(BoardObservation.analysis_id == run_id,
                                                   BoardObservation.ply == ply))
        db.add(BoardObservation(analysis_id=run_id, ply=ply, version=VERSION, data=data))
        db.commit()
        if progress:
            progress.finish_insight()
