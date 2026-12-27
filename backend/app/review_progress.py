"""Live review counters shared by the review worker and polling API."""
import threading


class ReviewProgress:
    def __init__(self):
        self.lock = threading.Lock()
        self.scanned = 0
        self.verified = 0
        self.queued = 0
        self.finished = 0

    def scan(self, count):
        with self.lock:
            self.scanned = max(self.scanned, count)

    def verify(self):
        with self.lock:
            self.verified += 1

    def queue_coach(self):
        with self.lock:
            self.queued += 1

    def finish_coach(self):
        with self.lock:
            self.finished += 1

    def snapshot(self):
        with self.lock:
            return {"scanned": self.scanned, "moves_verified": self.verified,
                    "coach_queued": self.queued, "coach_finished": self.finished}


_lock = threading.Lock()
_active = {}


def start(run_id):
    progress = ReviewProgress()
    with _lock:
        _active[run_id] = progress
    return progress


def get(run_id):
    with _lock:
        progress = _active.get(run_id)
    return progress.snapshot() if progress else None


def remove(run_id):
    with _lock:
        _active.pop(run_id, None)
