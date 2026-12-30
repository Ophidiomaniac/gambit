"""Bounded Stockfish checks for candidate moves in a skipped-turn position."""
import atexit
from functools import lru_cache
import logging
import os
import threading

import chess
import chess.engine

_lock = threading.Lock()
_log = logging.getLogger(__name__)


@lru_cache(maxsize=4096)
def _top_three(fen):
    board = chess.Board(fen)
    # Bound concurrent engine processes. Closing each process here also keeps
    # command-line jobs and test runners from retaining engine threads.
    with _lock:
        with chess.engine.SimpleEngine.popen_uci(
                os.environ.get("STOCKFISH_PATH", "/usr/games/stockfish"), timeout=15) as engine:
            engine.configure({"Threads": 1, "Hash": 32})
            infos = engine.analyse(board, chess.engine.Limit(nodes=250000, depth=16),
                                   multipv=min(3, board.legal_moves.count()))
            return frozenset(info["pv"][0].uci() for info in infos if info.get("pv"))


def top_moves(board):
    """Return the engine's top three legal moves, or no claims if unavailable."""
    if board.is_game_over() or not board.is_valid() or not board.legal_moves.count():
        return frozenset()
    try:
        return _top_three(board.fen())
    except (OSError, chess.engine.EngineError, TimeoutError) as exc:
        _log.warning("Move ranking unavailable: %s", exc)
        return frozenset()


def opponent_top_moves(before):
    """Rank the other side after a null move, with en passant expired.

    Passing while in check is invalid. If Stockfish is unavailable, omit
    prevention claims rather than infer importance from legal moves alone.
    """
    if before.is_check() or before.is_game_over():
        return frozenset()
    passed = before.copy(stack=False)
    passed.push(chess.Move.null())
    if not passed.is_valid() or not passed.legal_moves.count():
        return frozenset()
    return top_moves(passed)


# Reuse one bounded engine for narrated continuations. Material-only capture
# search cannot distinguish equal exchanges such as Qxd7 and Kxd7.
_best_engine = None


@lru_cache(maxsize=16384)
def _best_move(fen):
    global _best_engine
    board = chess.Board(fen)
    with _lock:
        try:
            if _best_engine is None:
                _best_engine = chess.engine.SimpleEngine.popen_uci(
                    os.environ.get("STOCKFISH_PATH", "/usr/games/stockfish"), timeout=15)
                _best_engine.configure({"Threads": 1, "Hash": 32})
            info = _best_engine.analyse(board, chess.engine.Limit(nodes=250000, depth=16))
            return info["pv"][0].uci() if info.get("pv") else None
        except (OSError, chess.engine.EngineError, TimeoutError) as exc:
            _log.warning("Best move unavailable: %s", exc)
            if _best_engine is not None:
                _best_engine.close()
                _best_engine = None
            return None


def best_move(board):
    """Return the engine's first choice, never a legal-move ordering fallback."""
    if not board.is_valid() or board.is_game_over():
        return None
    uci = _best_move(board.fen())
    if not uci:
        return None
    move = chess.Move.from_uci(uci)
    return move if move in board.legal_moves else None

def _close_best_engine():
    global _best_engine
    with _lock:
        if _best_engine is not None:
            try:
                _best_engine.quit()
            except (OSError, chess.engine.EngineError, TimeoutError):
                _best_engine.close()
            _best_engine = None


atexit.register(_close_best_engine)
