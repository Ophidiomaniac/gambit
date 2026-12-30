from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, JSON, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.models import utcnow


class StudyLine(Base):
    __tablename__ = "study_lines"
    __table_args__ = (UniqueConstraint("analysis_id", "line_key"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    analysis_id: Mapped[int] = mapped_column(ForeignKey("game_analyses.id"), index=True)
    root_ply: Mapped[int] = mapped_column(Integer)
    line_key: Mapped[str] = mapped_column(String(64))
    kind: Mapped[str] = mapped_column(String(24))
    moves: Mapped[list] = mapped_column(JSON)
    title: Mapped[str] = mapped_column(String(120))
    annotations: Mapped[list | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class CoachPosition(Base):
    __tablename__ = "coach_positions"
    analysis_id: Mapped[int] = mapped_column(ForeignKey("game_analyses.id"), primary_key=True)
    ply: Mapped[int] = mapped_column(Integer, primary_key=True)
    steps: Mapped[list] = mapped_column(JSON)
    model: Mapped[str] = mapped_column(String(128), default="board-rules")


class RatingEvent(Base):
    __tablename__ = "rating_events"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    event_key: Mapped[str] = mapped_column(String(64), unique=True)
    kind: Mapped[str] = mapped_column(String(24), index=True)
    rating: Mapped[int] = mapped_column(Integer)
    details: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)


class BoardObservation(Base):
    __tablename__ = "board_observations"
    analysis_id: Mapped[int] = mapped_column(ForeignKey("game_analyses.id"), primary_key=True)
    ply: Mapped[int] = mapped_column(Integer, primary_key=True)
    version: Mapped[int] = mapped_column(Integer)
    data: Mapped[dict] = mapped_column(JSON)
