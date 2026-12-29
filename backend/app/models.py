from datetime import datetime, timezone
from sqlalchemy import DateTime, String, Integer, Text, Boolean, ForeignKey, JSON, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from app.database import Base


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Owner(Base):
    __tablename__ = "owners"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    username: Mapped[str] = mapped_column(String(32), unique=True)
    password_hash: Mapped[str] = mapped_column(String(256))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class ChessAccount(Base):
    __tablename__ = "chess_accounts"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(String(64), unique=True)
    last_import_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Game(Base):
    __tablename__ = "games"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source_key: Mapped[str] = mapped_column(String(64), unique=True)
    url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    source: Mapped[str] = mapped_column(String(16), default="chesscom", server_default="chesscom")
    owner_colour: Mapped[str | None] = mapped_column(String(5), nullable=True)
    owner_outcome: Mapped[str | None] = mapped_column(String(8), nullable=True)
    pgn: Mapped[str] = mapped_column(Text)
    played_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    white: Mapped[str] = mapped_column(String(64))
    black: Mapped[str] = mapped_column(String(64))
    white_rating: Mapped[int | None] = mapped_column(Integer, nullable=True)
    black_rating: Mapped[int | None] = mapped_column(Integer, nullable=True)
    white_result: Mapped[str] = mapped_column(String(32))
    black_result: Mapped[str] = mapped_column(String(32))
    time_control: Mapped[str] = mapped_column(String(64))
    rated: Mapped[bool] = mapped_column(Boolean)
    opening: Mapped[str | None] = mapped_column(String(255), nullable=True)
    imported_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class AccountGame(Base):
    __tablename__ = "account_games"
    account_id: Mapped[int] = mapped_column(ForeignKey("chess_accounts.id"), primary_key=True)
    game_id: Mapped[int] = mapped_column(ForeignKey("games.id"), primary_key=True)
    colour: Mapped[str] = mapped_column(String(5))
    outcome: Mapped[str] = mapped_column(String(8))


class ImportJob(Base):
    __tablename__ = "import_jobs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("chess_accounts.id"))
    status: Mapped[str] = mapped_column(String(16), default="pending")
    total: Mapped[int] = mapped_column(Integer, default=0)
    completed: Mapped[int] = mapped_column(Integer, default=0)
    imported: Mapped[int] = mapped_column(Integer, default=0)
    skipped: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class Activity(Base):
    __tablename__ = "activity"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    event_key: Mapped[str] = mapped_column(String(64), unique=True)
    kind: Mapped[str] = mapped_column(String(32), index=True)
    count: Mapped[int] = mapped_column(Integer, default=1)
    occurred_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)
    details: Mapped[dict] = mapped_column(JSON, default=dict)


class GameAnalysis(Base):
    __tablename__ = "game_analyses"
    __table_args__ = (UniqueConstraint("game_id"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    game_id: Mapped[int] = mapped_column(ForeignKey("games.id"), index=True)
    version: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(16), default="pending")
    mode: Mapped[str] = mapped_column(String(16))
    settings: Mapped[dict] = mapped_column(JSON)
    engine: Mapped[str | None] = mapped_column(String(128), nullable=True)
    completed: Mapped[int] = mapped_column(Integer, default=0)
    total: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class AnalyzedMove(Base):
    __tablename__ = "analyzed_moves"
    analysis_id: Mapped[int] = mapped_column(ForeignKey("game_analyses.id"), primary_key=True)
    ply: Mapped[int] = mapped_column(Integer, primary_key=True)
    fen_before: Mapped[str] = mapped_column(String(128))
    fen_after: Mapped[str] = mapped_column(String(128))
    san: Mapped[str] = mapped_column(String(16))
    uci: Mapped[str] = mapped_column(String(5))
    colour: Mapped[str] = mapped_column(String(5))
    move_number: Mapped[int] = mapped_column(Integer)
    before_score: Mapped[dict] = mapped_column(JSON)
    after_score: Mapped[dict] = mapped_column(JSON)
    lines: Mapped[list] = mapped_column(JSON)
    after_lines: Mapped[list | None] = mapped_column(JSON, nullable=True)
    label: Mapped[str] = mapped_column(String(16))
    cp_loss: Mapped[int] = mapped_column(Integer)
    forced: Mapped[bool] = mapped_column(Boolean)

class WatchedVideo(Base):
    __tablename__ = "watched_videos"
    video_id: Mapped[str] = mapped_column(String(11), primary_key=True)
    watched_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

class DiscardedVideo(Base):
    __tablename__ = "discarded_videos"
    video_id: Mapped[str] = mapped_column(String(11), primary_key=True)
    discarded_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
