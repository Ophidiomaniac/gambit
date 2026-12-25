from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db
from ml.coaching import service

router = APIRouter(prefix="/api/coach", tags=["coach"])


class Question(BaseModel):
    question: str = Field(min_length=1, max_length=1000)


def call(fn, *args):
    try:
        return fn(*args)
    except service.CoachError as exc:
        raise HTTPException(exc.status, str(exc)) from exc


@router.get("/reviews/{analysis_id}/moves/{ply}")
def get_position(analysis_id: int, ply: int, db: Session = Depends(get_db)):
    return call(service.session_data, db, analysis_id, ply)


@router.post("/reviews/{analysis_id}/moves/{ply}/messages")
def ask(analysis_id: int, ply: int, body: Question, db: Session = Depends(get_db)):
    question = body.question.strip()
    if not question:
        raise HTTPException(422, "Question cannot be blank")
    return call(service.ask, db, analysis_id, ply, question)


@router.post("/reviews/{analysis_id}/moves/{ply}/lesson")
def save_lesson(analysis_id: int, ply: int, db: Session = Depends(get_db)):
    return call(service.save_lesson, db, analysis_id, ply)


@router.get("/lessons")
def lessons(db: Session = Depends(get_db)):
    return service.lessons(db)


@router.post("/lessons/{lesson_id}/review")
def review_lesson(lesson_id: int, db: Session = Depends(get_db)):
    return call(service.review_lesson, db, lesson_id)


@router.get("/weaknesses")
def weaknesses(db: Session = Depends(get_db)):
    return service.weaknesses(db)
