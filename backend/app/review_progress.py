"""Live review counters shared by the review worker and polling API."""
import threading


class ReviewProgress:
    def __init__(self):
        self.lock = threading.Lock()
        self.scanned = 0
        self.classified = 0
        self.queued = 0
        self.finished = 0
        self.inferred = 0
        self.search_depth = 0
        self.insights_queued = 0
        self.insights_finished = 0

    def scan(self, count):
        with self.lock:
            self.scanned = max(self.scanned, count)

    def classify(self):
        """Count a move once its final label has been assigned."""
        with self.lock:
            self.classified += 1

    def queue_insight(self):
        with self.lock:
            self.insights_queued += 1

    def finish_insight(self):
        with self.lock:
            self.insights_finished += 1

    def depth(self, depth):
        with self.lock:
            self.search_depth = max(self.search_depth, depth)

    def queue_coach(self):
        with self.lock:
            self.queued += 1

    def classifications_ready(self, count):
        with self.lock:
            self.classified = max(self.classified, count)

    def restart_coaching(self, total, completed):
        with self.lock:
            self.queued = total
            self.inferred = self.finished = completed

    def finish_inference(self):
        with self.lock:
            self.inferred += 1

    def finish_coach(self):
        with self.lock:
            self.finished += 1

    def snapshot(self):
        with self.lock:
            return {"scanned": self.scanned, "search_depth": self.search_depth, "moves_classified": self.classified, "moves_verified": self.classified,
                    "insights_queued": self.insights_queued, "insights_finished": self.insights_finished,
                    "coach_queued": self.queued, "coach_inferred": self.inferred, "coach_finished": self.finished}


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


def current(run_id):
    with _lock:
        return _active.get(run_id)


class ReviewCancelled(Exception):
    pass


class Cancellation:
    def __init__(self):
        self.event = threading.Event()
        self.lock = threading.Lock()
        self.engines = set()

    def check(self):
        if self.event.is_set():
            raise ReviewCancelled()

    def register(self, engine):
        with self.lock:
            self.check()
            self.engines.add(engine)

    def unregister(self, engine):
        with self.lock:
            self.engines.discard(engine)

    def cancel(self):
        with self.lock:
            self.event.set()
            for engine in self.engines:
                try:
                    engine.protocol.loop.call_soon_threadsafe(engine.protocol.send_line, "stop")
                except (RuntimeError, AttributeError):
                    pass


_cancellations = {}


def register_cancel(run_id):
    with _lock:
        token = Cancellation()
        _cancellations[run_id] = token
        return token


def cancellation(run_id):
    with _lock:
        return _cancellations.get(run_id)


def request_cancel(run_id):
    with _lock:
        token = _cancellations.get(run_id)
        if not token:
            return False
        token.cancel()
        return True


def finish_cancel(run_id):
    with _lock:
        token = _cancellations.pop(run_id, None)
        return bool(token and token.event.is_set())


def try_register_cancel(run_id):
    """Claim a review exactly once, including while it is queued."""
    with _lock:
        if run_id in _cancellations:
            return None
        token = Cancellation()
        _cancellations[run_id] = token
        return token


_events = []
_event_sequence = 0


def notify_complete(run_id, opponent):
    global _event_sequence
    with _lock:
        _event_sequence += 1
        _events.append({"id": _event_sequence, "analysis_id": run_id, "opponent": opponent})
        del _events[:-100]


def notifications(after=None):
    with _lock:
        return {"cursor": _event_sequence,
                "events": [e for e in _events if e["id"] > after] if after is not None else []}
