from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.coach_api import call
from app.database import get_db
from ml.coaching import study

router = APIRouter(prefix="/api/reviews", tags=["study"])


class BranchRequest(BaseModel):
    root_ply: int = Field(ge=0, le=500)
    moves: list[str] = Field(min_length=1, max_length=200)
    title: str = Field(default="Exploration", max_length=120)


@router.post("/{analysis_id}/branches")
def save_branch(analysis_id: int, body: BranchRequest, db: Session = Depends(get_db)):
    return call(study.save_line, db, analysis_id, body.root_ply, body.moves, body.title)
