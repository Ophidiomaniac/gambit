from app.coach_stream import events
from typing import Literal

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db
from ml.coaching import practice, progress, service, training, exploration
from ml.human import maia

router = APIRouter(prefix="/api/coach", tags=["coach"])


def call(fn, *args):
    try:
        return fn(*args)
    except service.CoachError as exc:
        from fastapi import HTTPException
        raise HTTPException(exc.status, str(exc)) from exc


class TrainingAnswer(BaseModel):
    uci: str = Field(pattern=r"^[a-h][1-8][a-h][1-8][qrbn]?$")
    attempt: str = Field(pattern=r"^[a-f0-9]{32}$")


@router.get("/weaknesses")
def weaknesses(db: Session = Depends(get_db)):
    return service.weaknesses(db)


@router.get("/training")
def training_positions(tag: str | None = None, db: Session = Depends(get_db)):
    return training.exercises(db, tag)


@router.post("/training/{analysis_id}/{ply}")
def training_answer(analysis_id: int, ply: int, body: TrainingAnswer, db: Session = Depends(get_db)):
    return call(training.answer, db, analysis_id, ply, body.uci, body.attempt)


@router.get("/progress")
def progress_report(db: Session = Depends(get_db)):
    return progress.report(db)


class HumanPosition(BaseModel):
    fen: str = Field(max_length=100)
    self_elo: int = Field(default=1500, ge=600, le=2600)
    opponent_elo: int = Field(default=1500, ge=600, le=2600)


@router.get("/maia/status")
def maia_status():
    return maia.status()


@router.post("/maia/position")
def human_position(body: HumanPosition):
    return call(maia.predict, body.fen, body.self_elo, body.opponent_elo)


class PracticeMove(BaseModel):
    fen: str = Field(max_length=200)
    uci: str = Field(pattern=r"^[a-h][1-8][a-h][1-8][qrbn]?$")
    learner_colour: Literal["white", "black"] | None = None
    hint_only: bool = False


@router.post("/practice/explain")
def explain_practice_move(body: PracticeMove):
    data = call(exploration.context, body.fen, body.uci)
    stream = (exploration.stream_hint(data, body.learner_colour) if body.hint_only
              else exploration.stream_comment(data, body.learner_colour))
    return StreamingResponse(events(stream), media_type="application/x-ndjson",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
