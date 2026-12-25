from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Game
from app.coach_api import call
from ml.bots import service

router = APIRouter(prefix="/api/bots", tags=["bots"])


class NewGame(BaseModel):
    colour: str = Field(default="random", pattern="^(random|white|black)$")
    engine: str = Field(default="maia", pattern="^(maia|stockfish)$")
    rating: int = Field(default=1500, ge=600, le=2600)


class MoveRequest(BaseModel):
    uci: str = Field(pattern=r"^[a-h][1-8][a-h][1-8][qrbn]?$")
    ply: int = Field(ge=0, le=1000)


@router.get("/active")
def active(db: Session = Depends(get_db)):
    games = db.scalars(select(Game).where(Game.source == "bot", Game.owner_outcome == "playing")
                       .order_by(Game.id.desc()))
    return [service.data(g) for g in games]


@router.post("")
def start(body: NewGame, db: Session = Depends(get_db)):
    return call(service.start, db, body.colour, body.engine, body.rating)


@router.get("/{game_id}")
def get(game_id: int, db: Session = Depends(get_db)):
    return call(lambda: service.data(service.get_game(db, game_id)))


@router.post("/{game_id}/move")
def move(game_id: int, body: MoveRequest, db: Session = Depends(get_db)):
    return call(service.play, db, game_id, body.uci, body.ply)


@router.post("/{game_id}/resign")
def resign(game_id: int, db: Session = Depends(get_db)):
    return call(service.resign, db, game_id)
