from datetime import datetime

from sqlalchemy import DateTime, Integer, JSON, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.models import utcnow


class NotationAttempt(Base):
    __tablename__ = "notation_attempts"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    fingerprint: Mapped[str] = mapped_column(String(64), index=True)
    pool_key: Mapped[str] = mapped_column(String(64), index=True)
    ply: Mapped[int] = mapped_column(Integer, default=0)
    exercise: Mapped[dict] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(12), default="active", index=True)
    rating_before: Mapped[int] = mapped_column(Integer)
    rating_after: Mapped[int | None] = mapped_column(Integer, nullable=True)
    time_limit: Mapped[int | None] = mapped_column(Integer, nullable=True)
    elapsed_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    repeat_count: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
