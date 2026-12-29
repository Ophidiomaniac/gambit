from fastapi import APIRouter, BackgroundTasks, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from typing import Literal
import hashlib

from app.coach_api import call
from app.database import get_db
from app.models import Activity
from ml.curriculum import enrich, verify
from ml.curriculum.study import chapters, endgame_replay, REVISION

router = APIRouter(prefix="/api/course-study", tags=["course study"])
Kind = Literal["opening", "endgame", "concept"]


class ReadChapter(BaseModel):
    chapter: int = Field(ge=0, le=20)


def progress_key(kind, lesson_id):
    return "study-read:" + hashlib.sha256(f"{kind}:{lesson_id}".encode()).hexdigest()[:40]


@router.get("/{kind}/{lesson_id}")
def get_study(kind: Kind, lesson_id: str, tasks: BackgroundTasks, db: Session = Depends(get_db)):
    material = call(chapters, kind, lesson_id)
    key = progress_key(kind, lesson_id)
    row = db.scalar(select(Activity).where(Activity.event_key == key))
    verify.schedule(tasks, db, kind, lesson_id)
    enrich.schedule(tasks, db, kind, lesson_id)
    audit_status, warnings = verify.status(db, kind, lesson_id)
    status, notes = enrich.status(db, kind, lesson_id)
    return {"chapters": material, "read": row.details.get("read", []) if row else [],
            "coach_status": status, "coach_notes": notes, "audit_status": audit_status, "audit_warnings": warnings, "revision": REVISION}


@router.post("/{kind}/{lesson_id}/read")
def mark_read(kind: Kind, lesson_id: str, body: ReadChapter, db: Session = Depends(get_db)):
    material = call(chapters, kind, lesson_id)
    if body.chapter >= len(material):
        from fastapi import HTTPException
        raise HTTPException(422, "Invalid chapter")
    key = progress_key(kind, lesson_id)
    row = db.scalar(select(Activity).where(Activity.event_key == key).with_for_update())
    if not row:
        row = Activity(event_key=key, kind="study_read_progress", count=1, details={"read": []})
        db.add(row)
    read = sorted(set(row.details.get("read", [])) | {body.chapter})
    row.details = {"read": read}
    db.commit()
    return {"read": read}


@router.post("/{kind}/{lesson_id}/coach")
def retry_coach(kind: Kind, lesson_id: str, tasks: BackgroundTasks, db: Session = Depends(get_db)):
    call(chapters, kind, lesson_id)
    enrich.schedule(tasks, db, kind, lesson_id, retry=True)
    status, notes = enrich.status(db, kind, lesson_id)
    return {"status": status, "notes": notes}


@router.post("/{kind}/{lesson_id}/audit")
def retry_audit(kind: Kind, lesson_id: str, tasks: BackgroundTasks, db: Session = Depends(get_db)):
    call(chapters, kind, lesson_id)
    verify.schedule(tasks, db, kind, lesson_id, retry=True)
    status, warnings = verify.status(db, kind, lesson_id)
    return {"status": status, "warnings": warnings}


@router.get("/{kind}/{lesson_id}/replay/{index}")
def replay_endgame(kind: Kind, lesson_id: str, index: int):
    from fastapi import HTTPException
    material = call(chapters, kind, lesson_id)
    if kind != "endgame" or not 0 <= index < len(material):
        raise HTTPException(404, "Example not found")
    return {"positions": endgame_replay(material[index]["positions"][0]["fen"])}
