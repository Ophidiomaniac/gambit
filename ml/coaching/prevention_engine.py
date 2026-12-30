"""Bounded Stockfish checks for candidate moves in a skipped-turn position."""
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
