"""Display metrics for saved games, including clearly identified rating sources."""
import io
from functools import lru_cache

import chess.pgn
from sqlalchemy import select

from app.models import AccountGame, Game
from app.study_models import RatingEvent


@lru_cache(maxsize=4096)
def pgn_metrics(pgn):
    game = chess.pgn.read_game(io.StringIO(pgn))
    if not game or game.errors:
        return None, None, None
    board, moves = game.board(), 0
    for move in game.mainline_moves():
        if moves == 0 or board.turn == chess.WHITE:
            moves += 1
        board.push(move)

    def delta(side):
        for suffix in ("RatingDiff", "RatingChange"):
            try:
                return int(game.headers[side + suffix])
            except (KeyError, ValueError):
                pass
        return None

    return moves, delta("White"), delta("Black")


def rapid_changes(db):
    """Difference from the previous recorded Rapid rating for the same account."""
    rows = db.execute(select(AccountGame.account_id, AccountGame.game_id, AccountGame.colour,
                             Game.white_rating, Game.black_rating, Game.rated)
                      .join(Game, Game.id == AccountGame.game_id).where(Game.source == "chesscom")
                      .order_by(Game.played_at, Game.id)).all()
    previous, changes = {}, {}
    for account, game_id, colour, white, black, rated in rows:
        rating = white if colour == "white" else black
        if not rated:
            changes[(account, game_id)] = (0, "Unrated game")
        elif rating is not None and account in previous:
            changes[(account, game_id)] = (rating - previous[account], "Change from previous imported Rapid rating")
        if rating is not None:
            previous[account] = rating
    return changes


def gambit_changes(db):
    previous, changes = None, {}
    for event in db.scalars(select(RatingEvent).where(RatingEvent.kind == "gambit")
                            .order_by(RatingEvent.created_at, RatingEvent.id)):
        anchor = previous if previous is not None else (event.details or {}).get("anchor")
        if anchor is not None and (event.details or {}).get("source") == "bot_play":
            changes[event.event_key] = (event.rating - anchor, "Gambit rating change")
        previous = event.rating
    return changes


def game_metrics(game, link, rapid, gambit):
    moves, white_delta, black_delta = pgn_metrics(game.pgn)
    colour = link.colour if link else game.owner_colour
    delta = white_delta if colour == "white" else black_delta if colour == "black" else None
    change = (delta, "PGN rating change") if delta is not None else None
    if change is None and game.source == "chesscom" and link:
        change = rapid.get((link.account_id, game.id))
    if change is None and game.source == "bot":
        change = gambit.get(f"gambit-game:{game.id}")
    return {"full_moves": moves, "rating_delta": change[0] if change else None,
            "rating_delta_source": change[1] if change else None}
