"""Global limits for review coaching across all active games."""
from contextlib import contextmanager
import os
import threading


def _limit(name, default):
    return max(1, min(24, int(os.environ.get(name, default))))


_slots = {
    "inference": threading.BoundedSemaphore(_limit("GAMBIT_COACH_WORKERS", 16)),
    "format": threading.BoundedSemaphore(_limit("GAMBIT_FORMAT_WORKERS", 4)),
}


@contextmanager
def coach_slot(stage, cancel=None):
    slot = _slots[stage]
    while not slot.acquire(timeout=.2):
        if cancel:
            cancel.check()
    try:
        if cancel:
            cancel.check()
        yield
    finally:
        slot.release()
