from ml.curriculum.study_layout import active_stages
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Activity
from ml.openings.course import COURSE, BY_ID, advance
from ml.openings import curriculum
from ml.openings.extra import GAMBIT_PARENTS
from ml.curriculum.difficulty import difficulty, easiest_first
from app.coach_api import call

router = APIRouter(prefix="/api/openings", tags=["openings"])


class Attempt(BaseModel):
    mode: str = Field(pattern="^(lesson|challenge)$")
    path: list[str] = Field(default_factory=list, max_length=100)
    move: str | None = Field(default=None, pattern=r"^[a-h][1-8][a-h][1-8][qrbn]?$")


def completed(db):
    events = db.scalars(select(Activity).where(Activity.kind.in_(
        ["opening_lesson_completed", "opening_challenge_completed"])))
    return {(e.details.get("lesson"), e.details.get("mode")) for e in events}


@router.get("")
def catalog(db: Session = Depends(get_db)):
    done = completed(db)
    progress = {e.event_key.removeprefix("course:"): e.details for e in db.scalars(
        select(Activity).where(Activity.kind == "course_progress"))}
    return easiest_first([{"id": l.id, "title": l.title, "colour": l.colour, "idea": l.idea, "difficulty": difficulty(l.id), "parent": GAMBIT_PARENTS.get(l.id),
             "stage_total": len(active_stages("opening", l.id, len(curriculum.stages_for(l)))),
             "lesson_done": (l.id, "lesson") in done, "challenge_done": (l.id, "challenge") in done,
             "started": l.id in progress, "stage": progress.get(l.id, {}).get("stage", 0),
             "completed": [int(k) for k,v in progress.get(l.id, {}).get("stages", {}).items() if v.get("done") and int(k) in active_stages("opening", l.id, len(curriculum.stages_for(l)))]}
            for l in COURSE])


@router.get("/{lesson_id}/maia")
def human_lines(lesson_id: str, db: Session = Depends(get_db)):
    from ml.openings.human import predictions
    from ml.coaching.human_steps import current_rating
    from ml.coaching.service import CoachError
    if lesson_id not in BY_ID:
        raise HTTPException(404, "Opening lesson not found")
    try:
        return predictions(lesson_id, current_rating(db))
    except CoachError as exc:
        raise HTTPException(exc.status, str(exc)) from exc


@router.post("/{lesson_id}")
def play(lesson_id: str, body: Attempt, db: Session = Depends(get_db)):
    lesson = BY_ID.get(lesson_id)
    if not lesson:
        raise HTTPException(404, "Opening lesson not found")
    try:
        state = advance(lesson, body.path, body.move)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    if state["complete"] and body.move is not None:
        key = f"opening:{lesson_id}:{body.mode}"
        if not db.scalar(select(Activity.id).where(Activity.event_key == key)):
            db.add(Activity(event_key=key, kind=f"opening_{body.mode}_completed",
                            count=1, details={"lesson": lesson_id, "mode": body.mode}))
            db.commit()
    if body.mode == "challenge":
        state["hint"] = None
    return state


class CurriculumAction(BaseModel):
    action: str = Field(pattern=r"^(open|reset|undo|next|move|finish_study)$")
    stage: int | None = Field(default=None, ge=0, le=10)
    move: str | None = Field(default=None, pattern=r"^[a-h][1-8][a-h][1-8][qrbn]?$")


@router.post("/{lesson_id}/session")
def course_session(lesson_id: str, body: CurriculumAction, db: Session = Depends(get_db)):
    return call(curriculum.session, db, lesson_id, body.action, body.stage, body.move)


@router.post("/{lesson_id}/coach")
def opening_coach(lesson_id: str, db: Session = Depends(get_db)):
    from fastapi.responses import StreamingResponse
    from app.coach_stream import events
    return StreamingResponse(events(call(curriculum.stream_error, db, lesson_id)),
                             media_type="application/x-ndjson",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
