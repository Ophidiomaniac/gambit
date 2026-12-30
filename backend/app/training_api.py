from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.coach_api import call
from ml.puzzles import service
from ml.endgames import course

router = APIRouter(prefix="/api/training", tags=["training"])


class Answer(BaseModel):
    move: str | None = Field(default=None, pattern=r"^[a-h][1-8][a-h][1-8][qrbn]?$")
    give_up: bool = False
    retry: bool = False


class PuzzleSelection(BaseModel):
    theme: str | None = None


class EndgameAction(BaseModel):
    action: str = Field(pattern=r"^(open|reset|next|move)$")
    stage: int | None = Field(default=None, ge=0, le=8)
    move: str | None = Field(default=None, pattern=r"^[a-h][1-8][a-h][1-8][qrbn]?$")


@router.get("/puzzles")
def puzzle_stats(db: Session = Depends(get_db)):
    return service.stats(db)


@router.post("/puzzles/next")
def next_puzzle(body: PuzzleSelection | None = None, db: Session = Depends(get_db)):
    return call(service.next_puzzle, db, body.theme if body else None)


@router.get("/puzzles/{attempt_id}")
def puzzle_attempt(attempt_id: int, db: Session = Depends(get_db)):
    return call(service.get_attempt, db, attempt_id)


@router.post("/puzzles/{attempt_id}")
def answer(attempt_id: int, body: Answer, db: Session = Depends(get_db)):
    return call(service.answer, db, attempt_id, body.move, body.give_up, body.retry)


@router.post("/puzzles/{attempt_id}/hint")
def puzzle_hint(attempt_id: int, db: Session = Depends(get_db)):
    return call(service.hint, db, attempt_id)


@router.get("/endgames")
def endgames(db: Session = Depends(get_db)):
    from sqlalchemy import select
    from app.models import Activity
    from ml.curriculum.progress import upgrade
    from ml.endgames.extended import BLACK_STUDIES
    from ml.curriculum.study_layout import active_stages
    from ml.curriculum.difficulty import difficulty, easiest_first
    rows = {a.event_key.removeprefix("endgame-course:"): upgrade(a.details, endgame=True) for a in
            db.scalars(select(Activity).where(Activity.kind == "endgame_progress"))}
    return easiest_first([{"id": c[0], "title": c[1], "idea": c[2], "difficulty": difficulty(c[0]), "colour": "black" if c[0] in BLACK_STUDIES else "white", "started": c[0] in rows, "stage_total": len(active_stages("endgame", c[0], 9)),
             "stage": rows.get(c[0], {}).get("stage", 0),
             "completed": [int(k) for k,v in rows.get(c[0], {}).get("stages", {}).items() if v["done"] and int(k) in active_stages("endgame", c[0], 9)]}
            for c in course.COURSES])


@router.post("/endgames/{course_id}")
def endgame_session(course_id: str, body: EndgameAction, db: Session = Depends(get_db)):
    return call(course.session, db, course_id, body.action, body.stage, body.move)
