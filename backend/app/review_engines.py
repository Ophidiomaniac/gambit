"""Shared, bounded Stockfish pools for simultaneous game reviews."""
from contextlib import ExitStack, contextmanager
import os
import threading

import chess.engine
from ml.endgames import syzygy


class ReviewEngines:
    def __init__(self, counts):
        self.counts = counts
        self.idle = [[], []]
        self.created = [0, 0]
        self.condition = threading.Condition()
        self.stack = ExitStack()
        self.name = "Stockfish"

    @contextmanager
    def lease(self, verification, cancellation, board):
        pool = int(verification)
        with self.condition:
            while not self.idle[pool] and self.created[pool] >= self.counts[pool]:
                if cancellation:
                    cancellation.check()
                self.condition.wait(timeout=.2)
            if cancellation:
                cancellation.check()
            if self.idle[pool]:
                engine = self.idle[pool].pop()
            else:
                engine = self.stack.enter_context(chess.engine.SimpleEngine.popen_uci(
                    os.environ.get("STOCKFISH_PATH", "/usr/games/stockfish"), timeout=15))
                engine.configure(syzygy.engine_options(engine, {"Threads": 1, "Hash": 64}, board))
                self.created[pool] += 1
                self.name = engine.id.get("name", "Stockfish")[:128]
        registered = False
        try:
            if cancellation:
                cancellation.register(engine)
                registered = True
            yield engine
        finally:
            if registered:
                cancellation.unregister(engine)
            with self.condition:
                self.idle[pool].append(engine)
                self.condition.notify_all()


_lock = threading.Lock()
_pool = None
_users = 0


@contextmanager
def shared_engines(count, verify_count):
    global _pool, _users
    with _lock:
        if _pool is None:
            _pool = ReviewEngines((count, verify_count))
        pool = _pool
        _users += 1
    try:
        yield pool
    finally:
        with _lock:
            _users -= 1
            if not _users:
                _pool = None
                pool.stack.close()
