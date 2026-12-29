"""Run review jobs away from the API worker pool."""
from concurrent.futures import ThreadPoolExecutor
import logging
import os

_executor = ThreadPoolExecutor(
    max_workers=max(1, min(8, int(os.environ.get("GAMBIT_REVIEW_JOBS", "4")))),
    thread_name_prefix="game-review",
)


def dispatch_review(fn, *args):
    future = _executor.submit(fn, *args)
    def finished(result):
        try:
            result.result()
        except Exception:
            logging.getLogger(__name__).exception("Review worker failed")
    future.add_done_callback(finished)
