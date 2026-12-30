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
    return {"chapters": material, "read": row.details.get("read", []) if row else [],
            "revision": REVISION}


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


@router.get("/{kind}/{lesson_id}/insight/{chapter}/{ply}")
def study_move_insight(kind: Kind, lesson_id: str, chapter: int, ply: int):
    from fastapi import HTTPException
    from ml.curriculum.study_slides import board_study_step
    material = call(chapters, kind, lesson_id)
    if not 0 <= chapter < len(material):
        raise HTTPException(404, "Study chapter not found")
    try:
        step = board_study_step(material[chapter], ply)
    except (ValueError, TypeError, KeyError):
        raise HTTPException(422, "Study move not found")
    return {"steps": [step], "use_llm": False}


class StudyMove(BaseModel):
    fen: str = Field(min_length=10, max_length=120)
    uci: str = Field(min_length=4, max_length=5)


@router.post("/move-insight")
def masterclass_move_insight(body: StudyMove):
    import chess
    from fastapi import HTTPException
    from ml.curriculum.study_slides import _board_study_step
    try:
        board = chess.Board(body.fen)
        if not board.is_valid():
            raise ValueError("Invalid position")
        step = _board_study_step(board.fen(), body.uci)
    except ValueError:
        raise HTTPException(422, "Invalid study position or move")
    return {"steps": [step], "use_llm": False}
