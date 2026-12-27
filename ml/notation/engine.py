"""Stockfish-preferred legal continuations for notation exercises."""
import os
from functools import lru_cache
from threading import Lock

import chess
import chess.engine

from ml.coaching.service import CoachError

_lock = Lock()
_engine = None


@lru_cache(maxsize=2048)
def preferred_line(fen):
    global _engine
    board = chess.Board(fen)
    with _lock:
        try:
            if _engine is None:
                _engine = chess.engine.SimpleEngine.popen_uci(
                    os.environ.get("STOCKFISH_PATH", "/usr/games/stockfish"), timeout=15)
                _engine.configure({"Threads": 1, "Hash": 32})
            info = _engine.analyse(board, chess.engine.Limit(depth=14, time=2))
            return tuple(m.uci() for m in info.get("pv", [])[:11])
        except (OSError, TimeoutError, chess.engine.EngineError) as exc:
            if _engine is not None:
                _engine.close()
                _engine = None
            raise CoachError(503, "Stockfish could not prepare a notation sequence") from exc


def close():
    global _engine
    with _lock:
        if _engine is not None:
            _engine.close()
            _engine = None
