"""Compact old reviews into durable statistics before removing their full game data."""
import hashlib
import threading
from sqlalchemy import delete, select

from app.models import AccountGame, Activity, AnalyzedMove, Game, GameAnalysis
from app.study_models import BoardObservation, CoachPosition, StudyLine
from ml.coaching import training
from ml.coaching.learner import owner_colour
from ml.coaching.summaries import summarize, basic_traits
from ml.coaching.opening_stats import family


def archive_key(source_key):
    return hashlib.sha256(("archived-game:" + source_key).encode()).hexdigest()


def archived(db, source_key):
    return db.scalar(select(Activity).where(Activity.event_key == archive_key(source_key),
                                          Activity.kind == "archived_game"))


def game_result(db, game):
    colour = owner_colour(db, game)
    link = db.scalar(select(AccountGame).where(AccountGame.game_id == game.id,
                     AccountGame.colour == colour).limit(1)) if colour else None
    outcome = game.owner_outcome or (link.outcome if link else None)
    rating = (game.white_rating if colour == "white" else game.black_rating) if colour else None
    return {"played_at": game.played_at.isoformat(), "outcome": outcome, "colour": colour, "source": game.source,
            "opening": game.opening, "opponent_rating": (game.black_rating if colour == "white" else game.white_rating) if colour else None,
            "chesscom_rating": rating if game.source == "chesscom" else None}


def archive(db, run):
    game = db.get(Game, run.game_id)
    if not game:
        return
    result = game_result(db, game)
    moves = list(db.scalars(select(AnalyzedMove).where(AnalyzedMove.analysis_id == run.id)))
    summary = summarize(moves, result["colour"])
    solved = training.solved_positions(db.scalars(select(Activity).where(Activity.kind.in_(training.PRACTICE_EVENT_KINDS))))
    solved_plies = {move.ply for move in moves if move.colour == result["colour"]
                    and (run.id, move.ply) in solved and training.eligible(move)}
    summary.update({"opening_family": family(game.opening, game.pgn), "traits_complete": True})
    previous = archived(db, game.source_key)
    prior_plies, legacy = archived_plies(previous.details if previous else {})
    solved_plies.update(prior_plies)
    summary.update({"solved_plies": sorted(solved_plies), "legacy_solved": legacy,
                    "solved_puzzles": max(len(solved_plies), legacy)})
    if not previous:
        db.add(Activity(event_key=archive_key(game.source_key), kind="archived_game", count=1,
                        details={**result, "source_key": game.source_key, **summary}))
    else:
        # A previously archived game can be analysed again. Keep one summary per
        # game and accumulate the practice completed before each eviction.
        previous.details = {**result, "source_key": game.source_key, **summary}
    db.execute(delete(BoardObservation).where(BoardObservation.analysis_id == run.id))
    db.execute(delete(CoachPosition).where(CoachPosition.analysis_id == run.id))
    db.execute(delete(StudyLine).where(StudyLine.analysis_id == run.id))
    db.execute(delete(AnalyzedMove).where(AnalyzedMove.analysis_id == run.id))
    db.delete(run)
    db.flush()


_retention_lock = threading.Lock()


def enforce(db):
    # Several reviews can finish together. Archive each batch only once.
    with _retention_lock:
        return _enforce_locked(db)


def _enforce_locked(db):
    # On reaching 30 completed reviews, archive the oldest ten together.
    runs = list(db.scalars(select(GameAnalysis).where(GameAnalysis.status == "complete")
                           .order_by(GameAnalysis.finished_at, GameAnalysis.id)))
    if len(runs) >= 30:
        from ml.coaching import ratings
        ratings.ensure_games(db)
    while len(runs) >= 30:
        for run in runs[:10]:
            archive(db, run)
        db.commit()
        runs = runs[10:]


def archived_plies(data):
    plies = set(data.get("solved_plies", []))
    legacy = data.get("legacy_solved", data.get("solved_puzzles", 0) if "solved_plies" not in data else 0)
    return plies, legacy


def load_archives(db):
    """Upgrade compact summaries without needing to rerun an engine."""
    rows = list(db.scalars(select(Activity).where(Activity.kind == "archived_game")))
    if not rows:
        return []
    games = {g.source_key: g for g in db.scalars(select(Game))}
    changed = False
    needs_plies = any("solved_plies" not in row.details for row in rows)
    review_ids = {}
    for event in db.scalars(select(Activity).where(Activity.kind == "game_review")) if needs_plies else []:
        details = event.details or {}
        if details.get("game_id") is not None and details.get("analysis_id") is not None:
            review_ids.setdefault(details["game_id"], set()).add(details["analysis_id"])
    solved = training.solved_positions(db.scalars(select(Activity).where(Activity.kind.in_(training.PRACTICE_EVENT_KINDS)))) if needs_plies else set()
    for row in rows:
        data = dict(row.details)
        game = games.get(data.get("source_key"))
        if "opening_family" not in data:
            data["opening_family"] = family(data.get("opening"), game.pgn if game else None)
        if "solved_plies" not in data:
            ids = review_ids.get(game.id, set()) if game else set()
            plies = {ply for run_id, ply in solved if run_id in ids and isinstance(ply, int)}
            count = data.get("solved_puzzles", 0)
            if len(plies) > count:
                plies = set()
            data["solved_plies"] = sorted(plies)
            data["legacy_solved"] = count if len(plies) < count else 0
        if "traits" not in data and game and data.get("colour"):
            data["traits"] = basic_traits(game.pgn, data["colour"])
            data["traits_complete"] = False
        if data != row.details:
            row.details = data
            changed = True
    if changed:
        db.commit()
    return [row.details for row in rows]
