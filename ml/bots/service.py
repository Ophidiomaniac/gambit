"""Persistent, resumable games against local chess opponents."""
import hashlib
import io
import os
import secrets
import threading
import uuid

import chess
import chess.engine
import chess.pgn
from sqlalchemy import select

from app.models import Activity, Game, utcnow
from ml.coaching import ratings
from ml.coaching.service import CoachError
from ml.human import maia

_start_lock = threading.Lock()


def opponent_move(board, engine, elo):
    if engine == "maia":
        # Lower-rated bots sample a little more broadly. This is a heuristic,
        # not a calibrated Elo guarantee.
        temperature = 1.0 + 0.25 * max(0, min(1, (1800 - elo) / 1200))
        options = maia.predict(board.fen(), elo, elo, count=1, sample=True,
                               temperature=temperature)["moves"]
        if not options:
            raise CoachError(503, "The opponent returned no move")
        return chess.Move.from_uci(options[0]["uci"])
    try:
        with chess.engine.SimpleEngine.popen_uci(os.environ.get("STOCKFISH_PATH", "/usr/games/stockfish"), timeout=15) as sf:
            option = sf.options["UCI_Elo"]
            target = max(option.min or 1320, min(option.max or 3190, elo))
            sf.configure({"Threads": 1, "Hash": 32, "UCI_LimitStrength": True, "UCI_Elo": target})
            move = sf.play(board, chess.engine.Limit(time=.35)).move
            if not move:
                raise ValueError("No move")
            return move
    except (OSError, TimeoutError, KeyError, ValueError, chess.engine.EngineError) as exc:
        raise CoachError(503, "Stockfish could not play this position") from exc


def board_for(game):
    parsed = chess.pgn.read_game(io.StringIO(game.pgn))
    if not parsed or parsed.errors:
        raise CoachError(500, "The saved bot game could not be read")
    return parsed.end().board()


def opponent_name(game):
    return game.black if game.owner_colour == "white" else game.white


def config(game):
    name = opponent_name(game)
    engine = "maia" if name.startswith("Maia ") else "stockfish"
    elo = game.black_rating if game.owner_colour == "white" else game.white_rating
    return engine, elo or 1500


def write_pgn(game, board, result="*"):
    pgn = chess.pgn.Game.from_board(board)
    pgn.headers.update({"Event": "Gambit bot game", "Site": "Gambit",
                        "Date": game.played_at.strftime("%Y.%m.%d"), "White": game.white,
                        "Black": game.black, "Result": result})
    if game.white_rating:
        pgn.headers["WhiteElo"] = str(game.white_rating)
    if game.black_rating:
        pgn.headers["BlackElo"] = str(game.black_rating)
    game.pgn = str(pgn)


def finish(db, game, board, outcome):
    game.owner_outcome = outcome
    game.white_result = "draw" if outcome == "draw" else "win" if (outcome == "win") == (game.owner_colour == "white") else "loss"
    game.black_result = "draw" if outcome == "draw" else "loss" if game.white_result == "win" else "win"
    white_won = (outcome == "win") == (game.owner_colour == "white")
    result = "1/2-1/2" if outcome == "draw" else "1-0" if white_won else "0-1"
    write_pgn(game, board, result)
    engine, elo = config(game)
    ratings.gambit_event(db, f"gambit-game:{game.id}", {"win": 1, "draw": .5, "loss": 0}[outcome],
                         elo, 20, {"game_id": game.id, "source": "bot_play", "engine": engine},
                         utcnow())
    db.add(Activity(event_key=f"bot-game:{game.id}", kind="bot_game", count=1,
                    details={"game_id": game.id, "outcome": outcome, "engine": engine}))


def finish_if_over(db, game, board):
    outcome = board.outcome(claim_draw=True)
    if not outcome:
        return False
    if outcome.winner is None:
        result = "draw"
    else:
        result = "win" if outcome.winner == (game.owner_colour == "white") else "loss"
    finish(db, game, board, result)
    return True


def data(game):
    board = board_for(game)
    replay = board.root()
    positions = [{"fen": replay.fen(), "ply": 0, "san": None, "uci": None}]
    for move in board.move_stack:
        san = replay.san(move)
        replay.push(move)
        positions.append({"fen": replay.fen(), "ply": len(positions), "san": san, "uci": move.uci()})
    engine, elo = config(game)
    return {"id": game.id, "colour": game.owner_colour, "engine": engine, "rating": elo,
            "outcome": game.owner_outcome, "positions": positions}


def start(db, colour, engine, elo):
    with _start_lock:
        return _start(db, colour, engine, elo)


def _start(db, colour, engine, elo):
    if db.scalar(select(Game.id).where(Game.source == "bot", Game.owner_outcome == "playing").limit(1)):
        raise CoachError(409, "Resume or resign the current bot game first")
    if engine == "maia" and not maia.status()["available"]:
        raise CoachError(503, "The human-style opponent is unavailable. Choose Stockfish or enable its model.")
    if engine == "stockfish" and elo < 1320:
        raise CoachError(422, "Stockfish ratings start at 1320")
    side = secrets.choice(("white", "black")) if colour == "random" else colour
    name = ("Maia" if engine == "maia" else "Stockfish") + " " + str(elo)
    game = Game(source_key=hashlib.sha256(("bot:" + uuid.uuid4().hex).encode()).hexdigest(),
                source="bot", owner_colour=side, owner_outcome="playing", played_at=utcnow(),
                white="You" if side == "white" else name, black=name if side == "white" else "You",
                white_rating=elo if side == "black" else None, black_rating=elo if side == "white" else None,
                white_result="unknown", black_result="unknown", time_control="unlimited", rated=False, pgn="")
    board = chess.Board()
    if side == "black":
        board.push(opponent_move(board, engine, elo))
    write_pgn(game, board)
    db.add(game)
    db.commit()
    return data(game)


def get_game(db, game_id, lock=False):
    query = select(Game).where(Game.id == game_id, Game.source == "bot")
    if lock:
        query = query.with_for_update()
    game = db.scalar(query)
    if not game:
        raise CoachError(404, "Bot game not found")
    return game


def play(db, game_id, uci, ply):
    game = get_game(db, game_id, True)
    board = board_for(game)
    if game.owner_outcome != "playing" or len(board.move_stack) != ply:
        raise CoachError(409, "The game has changed. Reload it before moving.")
    if board.turn != (game.owner_colour == "white"):
        raise CoachError(409, "It is the opponent's turn")
    try:
        move = chess.Move.from_uci(uci)
    except ValueError as exc:
        raise CoachError(422, "Invalid move") from exc
    if move not in board.legal_moves:
        raise CoachError(422, "Illegal move")
    board.push(move)
    if not finish_if_over(db, game, board):
        engine, elo = config(game)
        reply = opponent_move(board, engine, elo)
        if reply not in board.legal_moves:
            raise CoachError(503, "The opponent returned an illegal move")
        board.push(reply)
        if not finish_if_over(db, game, board):
            write_pgn(game, board)
    db.commit()
    return data(game)


def resign(db, game_id):
    game = get_game(db, game_id, True)
    if game.owner_outcome != "playing":
        return data(game)
    finish(db, game, board_for(game), "loss")
    db.commit()
    return data(game)
