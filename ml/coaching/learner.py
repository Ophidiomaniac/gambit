"""Recent owner move patterns, with sample sizes for coaching context."""
import chess
from sqlalchemy import select

from app.models import AccountGame, AnalyzedMove, Game, GameAnalysis
from ml.coaching.tactics import phase

ERRORS = {"inaccuracy", "mistake", "blunder", "miss"}


def owner_colour(db, game):
    colours = set(db.scalars(select(AccountGame.colour).where(AccountGame.game_id == game.id)))
    if not colours and game.owner_colour:
        colours.add(game.owner_colour)
    return next(iter(colours)) if len(colours) == 1 else None


def context(db, analysis_id, facts):
    run = db.get(GameAnalysis, analysis_id)
    game = db.get(Game, run.game_id)
    colour = owner_colour(db, game) if game else None
    if not colour or facts["colour"] != colour:
        return {"selected_move_is_owner": False, "personal_patterns": []}
    runs = db.scalars(select(GameAnalysis).where(GameAnalysis.status == "complete")
                      .join(Game, Game.id == GameAnalysis.game_id)
                      .order_by(Game.played_at.desc(), Game.id.desc(), GameAnalysis.version.desc()))
    seen, selected = set(), []
    for candidate in runs:
        if candidate.game_id in seen:
            continue
        seen.add(candidate.game_id)
        candidate_game = db.get(Game, candidate.game_id)
        candidate_colour = owner_colour(db, candidate_game) if candidate_game else None
        if candidate_colour:
            selected.append((candidate.id, candidate_colour))
        if len(selected) == 10:
            break
    totals = {}
    for run_id, side in selected:
        for move in db.scalars(select(AnalyzedMove).where(AnalyzedMove.analysis_id == run_id,
                                                         AnalyzedMove.colour == side)):
            bucket = totals.setdefault(phase(chess.Board(move.fen_before)), {"moves": 0, "errors": 0})
            bucket["moves"] += 1
            bucket["errors"] += int(not move.forced and move.label.lower() in ERRORS)
    return {"selected_move_is_owner": True, "sample_games": len(selected),
            "personal_patterns": [{"phase": name, **counts} for name, counts in sorted(totals.items())
                                  if counts["errors"] and counts["moves"] >= 5]}
