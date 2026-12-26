from datetime import datetime
from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, JSON, String
from sqlalchemy.orm import Mapped, mapped_column
from app.database import Base
from app.models import utcnow


class Puzzle(Base):
    __tablename__ = "general_puzzles"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    fingerprint: Mapped[str] = mapped_column(String(64), unique=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="1", index=True)
    fen: Mapped[str] = mapped_column(String(128))
    last_uci: Mapped[str | None] = mapped_column(String(5), nullable=True)
    solution: Mapped[list] = mapped_column(JSON)
    themes: Mapped[list] = mapped_column(JSON)
    rating: Mapped[int] = mapped_column(Integer, index=True)
    source: Mapped[str] = mapped_column(String(16), default="generated", server_default="generated")
    source_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    rating_deviation: Mapped[int | None] = mapped_column(Integer, nullable=True)
    popularity: Mapped[int | None] = mapped_column(Integer, nullable=True)
    plays: Mapped[int | None] = mapped_column(Integer, nullable=True)
    game_url: Mapped[str | None] = mapped_column(String(256), nullable=True)


class PuzzleAttempt(Base):
    __tablename__ = "general_puzzle_attempts"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    puzzle_id: Mapped[int] = mapped_column(ForeignKey("general_puzzles.id"), index=True)
    status: Mapped[str] = mapped_column(String(12), default="active", index=True)
    ply: Mapped[int] = mapped_column(Integer, default=0)
    calibration: Mapped[bool] = mapped_column(Boolean, default=False)
    hint_used: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    had_wrong_move: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    wrong_after_hint: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    off_line_uci: Mapped[str | None] = mapped_column(String(5), nullable=True)
    rating_before: Mapped[int] = mapped_column(Integer)
    rating_after: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
