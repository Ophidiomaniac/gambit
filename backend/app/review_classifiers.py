"""Shared CPU processes for deterministic board-mode move classification."""
from concurrent.futures import ProcessPoolExecutor, TimeoutError
import multiprocessing
import os
import threading

from app.classification import classify

_lock = threading.Lock()
_pool = None


def worker_count():
    return max(1, min(8, int(os.environ.get("GAMBIT_BOARD_CLASSIFY_WORKERS", "6"))))


def classify_parallel(board, move, before, after, lines, cancellation=None):
    global _pool
    with _lock:
        if _pool is None:
            # Spawn avoids forking a running web server with live engine threads.
            _pool = ProcessPoolExecutor(max_workers=worker_count(),
                                        mp_context=multiprocessing.get_context("spawn"))
        future = _pool.submit(classify, board.copy(stack=False), move, before, after, lines)
    while True:
        if cancellation and cancellation.event.is_set():
            future.cancel()
            cancellation.check()
        try:
            return future.result(timeout=.2)
        except TimeoutError:
            if future.done():
                raise


def close():
    global _pool
    with _lock:
        pool, _pool = _pool, None
    if pool:
        pool.shutdown(wait=True, cancel_futures=True)
