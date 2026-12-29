"""Generate optional, cached coaching supplements from reviewed in-app material."""
import hashlib
import json
import logging
import re
import threading
import time

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.models import Activity
from ml.coaching import llm, coach_chain
from ml.curriculum import verify
import chess.engine
from ml.curriculum.study import REVISION, chapters

_lock = threading.Lock()
_running = set()
_failed = {}
_worker = threading.Semaphore(1)
log = logging.getLogger(__name__)


def cache_key(kind, lesson_id):
    digest = hashlib.sha256(f"{REVISION}:{kind}:{lesson_id}".encode()).hexdigest()[:40]
    return "study-coach:" + digest


def status(db, kind, lesson_id):
    key = cache_key(kind, lesson_id)
    row = db.scalar(select(Activity).where(Activity.event_key == key))
    notes = row.details.get("notes", []) if row else []
    with _lock:
        if key in _running:
            return "pending", notes
        if row and notes and all(notes):
            return "ready", notes
        if key in _failed or row:
            return "unavailable", notes
    return "idle", []


def schedule(tasks, db, kind, lesson_id, retry=False):
    key = cache_key(kind, lesson_id)
    state, _ = status(db, kind, lesson_id)
    if state in ("ready", "pending") or (state == "unavailable" and not retry):
        return
    with _lock:
        if key in _running:
            return
        _failed.pop(key, None)
        _running.add(key)
    tasks.add_task(generate, db.get_bind(), kind, lesson_id, key)


def parse_notes(raw, count):
    raw = raw.strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.I)
    data = coach_chain.parse_object(raw)
    notes = data.get("notes") if isinstance(data, dict) else None
    if not isinstance(notes, list) or len(notes) != count:
        raise ValueError("Invalid chapter count")
    cleaned = []
    notation = re.compile(r"https?://|\b(?:[KQRBN][a-h]?[1-8]?x?[a-h][1-8]|[a-h]x[a-h][1-8]|[a-h][1-8](?:=[QRBN])?|O-O(?:-O)?)\b")
    for note in notes:
        if isinstance(note, str):
            note = re.split(r"(?<=[.!?])\s+", note.strip())
        if not isinstance(note, list) or not 1 <= len(note) <= 12 or any(not isinstance(s, str) for s in note):
            raise ValueError("Invalid chapter lines")
        # Board moves are supplied separately by the verified examples.
        lines = [s.strip() for s in note if s.strip() and not notation.search(s)]
        if not lines or len(" ".join(lines)) < 40 or any(len(s) > 300 for s in lines):
            raise ValueError("No usable conceptual note")
        cleaned.append(" ".join(lines))
    return cleaned


def generate(bind, kind, lesson_id, key):
    try:
        material = chapters(kind, lesson_id)
        warnings, checks = [], []
        if kind in ("opening", "concept"):
            verify.ensure(bind, kind, lesson_id)
            with Session(bind) as db:
                _, warnings = verify.status(db, kind, lesson_id)
                checks = verify.evidence(db, kind, lesson_id)
        with Session(bind) as db:
            row = db.scalar(select(Activity).where(Activity.event_key == key))
            notes = list(row.details.get("notes", [])) if row else []
        if len(notes) != len(material):
            notes = [None] * len(material)
        model = "local-model"
        for index, chapter in enumerate(material):
            if notes[index]:
                continue
            # Small, independent requests avoid truncating a whole course's
            # structured output. Save each successful chapter for future retries.
            data = {"chapters": [{k: chapter[k] for k in ("title", "paragraphs", "question", "answer")}],
                    "stockfish_warnings": warnings[:8], "stockfish_checks": checks[:8]}
            for attempt in range(2):
                try:
                    with _worker:
                        raw, model = coach_chain.generate("lesson", data)
                    notes[index] = parse_notes(raw, 1)[0]
                    break
                except (llm.CoachUnavailable, ValueError, TypeError, KeyError) as exc:
                    log.warning("Course coach chapter %s/%s/%s failed (%s), attempt %s",
                                kind, lesson_id, index + 1, type(exc).__name__, attempt + 1)
            if notes[index]:
                with Session(bind) as db:
                    row = db.scalar(select(Activity).where(Activity.event_key == key))
                    details = {"notes": list(notes), "model": model, "revision": REVISION}
                    if row:
                        row.details = details
                    else:
                        db.add(Activity(event_key=key, kind="study_coach_cache", count=1, details=details))
                    db.commit()
        with _lock:
            if not all(notes):
                _failed[key] = time.monotonic()
            else:
                _failed.pop(key, None)
    except (llm.CoachUnavailable, SQLAlchemyError, ValueError, TypeError, KeyError, OSError, TimeoutError, chess.engine.EngineError) as exc:
        log.warning("Course coach supplement unavailable for %s/%s (%s)",
                    kind, lesson_id, type(exc).__name__)
        with _lock:
            _failed[key] = time.monotonic()
    finally:
        with _lock:
            _running.discard(key)
