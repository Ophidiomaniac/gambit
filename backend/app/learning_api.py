from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.coach_api import call
from app.database import get_db
from ml.learning import courses
from ml.curriculum.content import CONTENT

router = APIRouter(prefix="/api/learning", tags=["learning"])
Category = Literal["fundamentals", "gambits", "traps", "midgame", "calculation", "defense", "structures"]


@router.get("/watches")
def watches():
    return CONTENT["miscellaneous_watches"]


@router.get("/coverage")
def coverage():
    from ml.learning.catalog import BY_ID as concepts
    from ml.openings.course import BY_ID as openings
    from ml.endgames.course import BY_ID as endgames
    titles = {**{k: v.title for k, v in concepts.items()},
              **{k: v.title for k, v in openings.items()},
              **{k: v[1] for k, v in endgames.items()},
              "notation:tutorial": "Notation tutorial"}
    return [{"topic": topic, "lessons": [{"id": ident, "title": titles[ident]} for ident in ids]}
            for topic, ids in CONTENT["fundamentals_checklist"].items()]


class Reflection(BaseModel):
    assessment: Literal["white_better", "white_slightly", "equal", "black_slightly", "black_better"]
    reasoning: str = Field(min_length=1, max_length=600)
    candidate: str = Field(default="", max_length=80)


class LearningAction(BaseModel):
    action: Literal["open", "reset", "next", "move", "forward", "back", "reflect"]
    stage: int | None = Field(default=None, ge=0, le=29)
    move: str | None = Field(default=None, pattern=r"^[a-h][1-8][a-h][1-8][qrbn]?$")
    reflection: Reflection | None = None


@router.get("")
def catalog(category: Category | None = None, db: Session = Depends(get_db)):
    return courses.catalog(db, category)


@router.post("/{lesson_id}/session")
def session(lesson_id: str, body: LearningAction, tasks: BackgroundTasks, db: Session = Depends(get_db)):
    result = call(courses.session, db, lesson_id, body.action, body.stage, body.move,
                  body.reflection.model_dump() if body.reflection else None)
    if lesson_id in ("exchange-workshop", "strong-moves-masterclass") and body.action == "open":
        from ml.curriculum import verify
        verify.schedule(tasks, db, "concept", lesson_id)
    return result
