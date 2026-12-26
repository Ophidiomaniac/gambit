from threading import Lock
import logging
from sqlalchemy import select
from sqlalchemy.orm import Session
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel, Field
from app.database import get_db
from app.models import Activity
from ml.patterns.catalog import PATTERNS, BY_ID
from ml.patterns import engine, lessons

router = APIRouter(prefix="/api/patterns", tags=["common patterns"])
_lock = Lock()
_running = set()
_failed = set()
log = logging.getLogger(__name__)
LEVELS = {1: "Beginner", 2: "Foundation", 3: "Intermediate", 4: "Advanced", 5: "Expert"}


def progress_key(ident):
    return "pattern-progress:" + ident


def lookup(ident):
    if ident not in BY_ID:
        raise HTTPException(404, "Pattern not found")
    return BY_ID[ident]


def run(bind, pattern):
    try:
        engine.generate(bind, pattern)
        with _lock:
            _failed.discard(pattern.id)
    except Exception:
        log.exception("Pattern analysis failed for %s", pattern.id)
        with _lock:
            _failed.add(pattern.id)
    finally:
        with _lock:
            _running.discard(pattern.id)


def schedule(tasks, db, pattern, retry=False):
    with _lock:
        if retry:
            _failed.discard(pattern.id)
        if pattern.id in _running or pattern.id in _failed:
            return
        _running.add(pattern.id)
    tasks.add_task(run, db.get_bind(), pattern)


def summary(p, completed):
    return {"id": p.id, "title": p.title, "phase": p.phase, "context": p.context,
            "description": p.white, "fen": engine.board_for(p).fen(),
            "difficulty": {"level": p.level, "label": LEVELS[p.level],
                           "reason": "Estimated from the structure and calculation required.", "order": p.level},
            "completed": completed, "stage_total": 10}


@router.get("")
def catalog(db: Session = Depends(get_db)):
    rows = db.scalars(select(Activity).where(Activity.kind == "pattern_progress"))
    progress = {r.event_key.removeprefix("pattern-progress:"): r.details.get("completed", []) for r in rows}
    return [summary(p, progress.get(p.id, [])) for p in PATTERNS]


@router.get("/{ident}")
def detail(ident: str, tasks: BackgroundTasks, db: Session = Depends(get_db)):
    p = lookup(ident)
    cached = engine.stored(db, p)
    row = db.scalar(select(Activity).where(Activity.event_key == progress_key(ident)))
    completed = row.details.get("completed", []) if row else []
    if not cached:
        schedule(tasks, db, p)
    with _lock:
        status = "ready" if cached else "unavailable" if ident in _failed else "pending"
    return {**summary(p, completed), "sections": lessons.sections(p, cached), "analysis_status": status}


class Progress(BaseModel):
    stage: int = Field(ge=0, le=9)


@router.post("/{ident}/progress")
def mark(ident: str, body: Progress, db: Session = Depends(get_db)):
    lookup(ident)
    with _lock:
        row = db.scalar(select(Activity).where(Activity.event_key == progress_key(ident)).with_for_update())
        if not row:
            row = Activity(event_key=progress_key(ident), kind="pattern_progress", count=1,
                           details={"completed": []})
            db.add(row)
        completed = sorted(set(row.details.get("completed", [])) | {body.stage})
        row.details = {"completed": completed}
        if len(completed) == 10:
            event = "pattern-complete:" + ident
            if not db.scalar(select(Activity.id).where(Activity.event_key == event)):
                db.add(Activity(event_key=event, kind="pattern_completed", count=1, details={"pattern": ident}))
        db.commit()
    return {"completed": completed}


@router.post("/{ident}/retry")
def retry(ident: str, tasks: BackgroundTasks, db: Session = Depends(get_db)):
    p = lookup(ident)
    if not engine.stored(db, p):
        schedule(tasks, db, p, retry=True)
    return {"ok": True}
