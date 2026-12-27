from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.coach_api import call
from ml.notation import service

router = APIRouter(prefix="/api/notation", tags=["notation"])


class NotationAnswer(BaseModel):
    response: str | None = Field(default=None, pattern=r"^[a-h][1-8]([a-h][1-8][qrbn]?)?$")
    give_up: bool = False


@router.get("/tutorial")
def tutorial():
    from ml.notation.tutorial import tutorial as guided_tutorial
    return guided_tutorial()


@router.get("/stats")
def stats(db: Session = Depends(get_db)):
    return service.stats(db)


@router.post("/next")
def next_exercise(db: Session = Depends(get_db)):
    return call(service.next_attempt, db)


@router.post("/{attempt_id}/answer")
def answer(attempt_id: int, body: NotationAnswer, db: Session = Depends(get_db)):
    return call(service.answer, db, attempt_id, body.response, body.give_up)
