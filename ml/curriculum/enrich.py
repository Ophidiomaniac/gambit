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
    if row:
        return "ready", row.details.get("notes", [])
    with _lock:
        if key in _running:
            return "pending", []
        if time.monotonic() - _failed.get(key, -10000) < 300:
            return "unavailable", []
    return "idle", []


def schedule(tasks, db, kind, lesson_id, retry=False):
    key = cache_key(kind, lesson_id)
    state, _ = status(db, kind, lesson_id)
    if state in ("ready", "pending") or (state == "unavailable" and not retry):
        return
    with _lock:
        if key in _running:
            return
        _running.add(key)
    tasks.add_task(generate, db.get_bind(), kind, lesson_id, key)


def parse_notes(raw, count):
    raw = raw.strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.I)
    data = json.loads(raw)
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
        data = {"chapters": [{"title": c["title"], "paragraphs": c["paragraphs"],
                              "question": c["question"], "answer": c["answer"]} for c in material],
                "stockfish_warnings": warnings[:24], "stockfish_checks": checks[:24]}
        with _worker:
            raw, model = coach_chain.generate("lesson", data)
        notes = parse_notes(raw, len(material))
        with Session(bind) as db:
            if not db.scalar(select(Activity.id).where(Activity.event_key == key)):
                db.add(Activity(event_key=key, kind="study_coach_cache", count=1,
                                details={"notes": notes, "model": model, "revision": REVISION}))
                db.commit()
    except (llm.CoachUnavailable, SQLAlchemyError, ValueError, TypeError, KeyError, OSError, TimeoutError, chess.engine.EngineError) as exc:
        log.warning("Course coach supplement unavailable for %s/%s (%s)",
                    kind, lesson_id, type(exc).__name__)
        with _lock:
            _failed[key] = time.monotonic()
    finally:
        with _lock:
            _running.discard(key)
