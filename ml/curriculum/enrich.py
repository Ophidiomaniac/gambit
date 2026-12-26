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
from ml.coaching import llm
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
        if not isinstance(note, str) or not 40 <= len(note.strip()) <= 650:
            raise ValueError("Invalid note length")
        # Keep only conceptual sentences. Board moves always come from the
        # separately validated examples, including when a model adds notation.
        sentences = re.split(r"(?<=[.!?])\s+", note.strip())
        text = " ".join(s for s in sentences if not notation.search(s)).strip()
        if len(text) < 40:
            raise ValueError("No usable conceptual note")
        cleaned.append(text)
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
        prompt = [
            {"role": "system", "content":
             "You are a chess teacher. Expand each supplied chapter with one useful conceptual paragraph. "
             "Explain a causal connection between the position and the plan, and give a concrete way to "
             "recognise or test it. Add insight instead of repeating the chapter or using generic advice. "
             "Use only the supplied material. Each paragraph should be distinct, around 45 to 75 words. "
             "Stockfish warnings identify teaching moves that may be inferior. Describe those as alternatives or mistakes, never as best play. "
              "Do not invent moves, variations, historical claims, evaluations or links. Do not use algebraic move notation. "
             "Return only JSON in the form {\"notes\":[\"paragraph for chapter 1\"]}, one entry per chapter."},
            {"role": "user", "content": json.dumps({
                "chapters": [{"title": c["title"], "paragraphs": c["paragraphs"], "question": c["question"],
                              "answer": c["answer"]} for c in material],
                "stockfish_warnings": warnings[:24], "stockfish_checks": checks[:24]})},
        ]
        with _worker:
            raw, model = llm.complete(prompt, max_tokens=3072, reasoning_budget=1024, visible_limit=6000)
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
