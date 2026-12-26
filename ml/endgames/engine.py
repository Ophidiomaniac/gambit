"""Reuse one Stockfish process for endgame teaching positions."""
from contextlib import contextmanager
import os
import threading

import chess.engine
from ml.endgames import syzygy

_lock = threading.Lock()
_engine = None
_tables = None
_timer = None


def _close():
    global _engine, _tables
    if _engine is not None:
        _engine.close()
    _engine = _tables = None


def close():
    global _timer
    with _lock:
        if _timer is not None:
            _timer.cancel()
            _timer = None
        _close()


def _schedule_close():
    global _timer
    def idle_close():
        global _timer
        with _lock:
            if _timer is timer:
                _close()
                _timer = None
    timer = threading.Timer(5, idle_close)
    timer.daemon = True
    _timer = timer
    timer.start()


@contextmanager
def session():
    global _engine, _tables, _timer
    with _lock:
        if _timer is not None:
            _timer.cancel()
            _timer = None
        try:
            if _engine is None:
                _engine = chess.engine.SimpleEngine.popen_uci(
                    os.environ.get("STOCKFISH_PATH", "/usr/games/stockfish"), timeout=15)
            path = syzygy.installed_path()
            if _tables != (path or False):
                options = syzygy.engine_options(_engine, {"Threads": 1, "Hash": 32})
                if not path and _tables:
                    options["SyzygyPath"] = ""
                _engine.configure(options)
                _tables = path or False
            yield _engine
        except (OSError, TimeoutError, chess.engine.EngineError):
            _close()
            raise
        finally:
            if _engine is not None:
                _schedule_close()
