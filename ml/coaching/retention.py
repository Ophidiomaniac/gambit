"""Compact old reviews into durable statistics before removing their full game data."""
import hashlib
from collections import Counter
import chess
from sqlalchemy import delete, select

from app.models import AccountGame, Activity, AnalyzedMove, Game, GameAnalysis
from app.study_models import CoachPosition, StudyLine
from ml.coaching import training
from ml.coaching.learner import owner_colour, ERRORS
from ml.coaching.tactics import phase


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
    phases, labels = {}, {"white": Counter(), "black": Counter()}
    solved = training.solved_positions(db.scalars(select(Activity).where(Activity.kind.in_(training.PRACTICE_EVENT_KINDS))))
    solved_count = 0
    for move in db.scalars(select(AnalyzedMove).where(AnalyzedMove.analysis_id == run.id)):
        labels[move.colour][move.label] += 1
        if move.colour == result["colour"]:
            if (run.id, move.ply) in solved and training.eligible(move):
                solved_count += 1
            bucket = phases.setdefault(phase(chess.Board(move.fen_before)), {"moves": 0, "errors": 0})
            bucket["moves"] += 1
            bucket["errors"] += int(not move.forced and move.label.lower() in ERRORS)
    previous = archived(db, game.source_key)
    if not previous:
        db.add(Activity(event_key=archive_key(game.source_key), kind="archived_game", count=1,
                        details={**result, "source_key": game.source_key, "phases": phases,
                                 "labels": labels, "solved_puzzles": solved_count}))
    else:
        # A previously archived game can be analysed again. Keep one summary per
        # game and accumulate the practice completed before each eviction.
        previous.details = {**result, "source_key": game.source_key, "phases": phases,
                            "labels": labels, "solved_puzzles": previous.details.get("solved_puzzles", 0) + solved_count}
    db.execute(delete(CoachPosition).where(CoachPosition.analysis_id == run.id))
    db.execute(delete(StudyLine).where(StudyLine.analysis_id == run.id))
    db.execute(delete(AnalyzedMove).where(AnalyzedMove.analysis_id == run.id))
    db.delete(run)
    db.flush()


def enforce(db):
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
