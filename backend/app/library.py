from app.review_state import engine_ready
from collections import defaultdict
import hashlib
import io
import re
import threading
import time
from datetime import date, datetime, time as day_time, timedelta, timezone
from urllib.parse import unquote, urlparse

import chess.pgn
import httpx
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select, func, case
from sqlalchemy.orm import Session

from app.database import get_db, engine
from app.models import AccountGame, Activity, AnalyzedMove, ChessAccount, Game, GameAnalysis, ImportJob, utcnow
from app.classification import accuracy_from_counts
from app.library_metrics import game_metrics, gambit_changes, rapid_changes

router = APIRouter(prefix="/api/library", tags=["library"])
import_lock = threading.Lock()
USERNAME = r"^[A-Za-z0-9_-]{1,64}$"


class ImportRequest(BaseModel):
    username: str = Field(pattern=USERNAME)


def fetch_json(client: httpx.Client, path: str):
    for attempt in range(3):
        response = client.get("https://api.chess.com/pub/player/" + path)
        if response.status_code == 429 and attempt < 2:
            time.sleep(2 ** attempt)
            continue
        if response.status_code == 404:
            raise ValueError("Chess.com account or archive not found")
        response.raise_for_status()
        return response.json()
    raise ValueError("Chess.com rate limit reached")


def chess_client():
    return httpx.Client(timeout=25, headers={"User-Agent": "Gambit-Local-Chess-Trainer/1.0", "Accept": "application/json"})


def archive_paths(client, username):
    data = fetch_json(client, username + "/games/archives")
    paths = []
    for url in data.get("archives", []):
        match = re.fullmatch(r"/pub/player/" + re.escape(username) + r"/games/(\d{4})/(\d{2})", urlparse(url).path, re.I)
        if match:
            paths.append(username + "/games/" + match[1] + "/" + match[2])
    return sorted(set(paths))


def normalize_game(raw, username):
    if raw.get("time_class") != "rapid" or raw.get("rules", "chess") != "chess":
        return None
    white, black = raw.get("white", {}), raw.get("black", {})
    w, b = white.get("username", ""), black.get("username", "")
    colour = "white" if w.lower() == username else "black" if b.lower() == username else None
    url, pgn = raw.get("url", ""), raw.get("pgn", "")
    if not colour or not url or not pgn or not isinstance(raw.get("end_time"), (int, float)):
        return None
    headers = chess.pgn.read_headers(io.StringIO(pgn)) or {}
    eco = raw.get("eco") or headers.get("ECOUrl") or ""
    opening = unquote(urlparse(eco).path.rsplit("/", 1)[-1]).replace("-", " ").replace("_", " ") if eco else headers.get("Opening")
    side, other = (white, black) if colour == "white" else (black, white)
    outcome = "win" if side.get("result") == "win" else "loss" if other.get("result") == "win" else "draw"
    return {
        "source_key": hashlib.sha256(url.encode()).hexdigest(), "url": url, "pgn": pgn,
        "played_at": datetime.fromtimestamp(raw["end_time"], timezone.utc).replace(tzinfo=None),
        "white": w, "black": b, "white_rating": white.get("rating"), "black_rating": black.get("rating"),
        "white_result": white.get("result", ""), "black_result": black.get("result", ""),
        "time_control": str(raw.get("time_control", "")), "rated": bool(raw.get("rated")),
        "opening": opening[:255] if opening else None, "colour": colour, "outcome": outcome,
    }

def save_game(db, raw, account):
    data = normalize_game(raw, account.username)
    if not data:
        return False
    colour, outcome = data.pop("colour"), data.pop("outcome")
    game = db.scalar(select(Game).where(Game.source_key == data["source_key"]))
    created = game is None
    if created:
        game = Game(**data)
        db.add(game)
        db.flush()
    if not db.get(AccountGame, (account.id, game.id)):
        db.add(AccountGame(account_id=account.id, game_id=game.id, colour=colour, outcome=outcome))
    return created


def run_import(job_id, db_engine):
    try:
        with Session(db_engine) as db, chess_client() as client:
            job = db.get(ImportJob, job_id)
            account = db.get(ChessAccount, job.account_id)
            job.status = "running"
            db.commit()
            paths = archive_paths(client, account.username)
            if account.last_import_at:
                cutoff = account.last_import_at.strftime("%Y/%m")
                paths = [p for p in paths if "/".join(p.split("/")[-2:]) >= cutoff]
            job.total = len(paths)
            db.commit()
            for path in paths:
                for raw in fetch_json(client, path).get("games", []):
                    if raw.get("time_class") != "rapid":
                        continue
                    if save_game(db, raw, account):
                        job.imported += 1
                    else:
                        job.skipped += 1
                job.completed += 1
                db.commit()
            account.last_import_at = utcnow()
            job.status = "complete"
            job.finished_at = utcnow()
            if job.imported:
                db.add(Activity(event_key="import:" + str(job.id), kind="import", count=job.imported,
                                details={"username": account.username, "job_id": job.id}))
            db.commit()
    except Exception as exc:
        with Session(db_engine) as db:
            job = db.get(ImportJob, job_id)
            if job:
                job.status = "failed"
                job.error = str(exc)[:500]
                job.finished_at = utcnow()
                db.commit()
    finally:
        import_lock.release()


def job_data(job):
    return {k: getattr(job, k) for k in ("id", "status", "total", "completed", "imported", "skipped", "error")}


@router.post("/imports", status_code=202)
def start_import(body: ImportRequest, tasks: BackgroundTasks, db: Session = Depends(get_db)):
    if not import_lock.acquire(blocking=False):
        raise HTTPException(409, "An import is already running")
    try:
        username = body.username.lower()
        # A previous process may have stopped while an import was running.
        for old in db.scalars(select(ImportJob).where(ImportJob.status.in_(["pending", "running"]))):
            old.status = "failed"
            old.error = "Import interrupted by a restart"
            old.finished_at = utcnow()
        account = db.scalar(select(ChessAccount).where(ChessAccount.username == username))
        if not account:
            account = ChessAccount(username=username)
            db.add(account)
            db.flush()
        job = ImportJob(account_id=account.id)
        db.add(job)
        db.commit()
        result = job_data(job)
        tasks.add_task(run_import, job.id, db.get_bind())
        return result
    except Exception:
        import_lock.release()
        raise


@router.get("/imports/{job_id}")
def import_status(job_id: int, db: Session = Depends(get_db)):
    job = db.get(ImportJob, job_id)
    if not job:
        raise HTTPException(404, "Import not found")
    return job_data(job)

@router.get("/accounts")
def accounts(db: Session = Depends(get_db)):
    return [{"id": a.id, "username": a.username, "last_import_at": a.last_import_at}
            for a in db.scalars(select(ChessAccount).order_by(ChessAccount.username))]


@router.get("/accounts/lookup/{username}")
def lookup(username: str, db: Session = Depends(get_db)):
    if not re.fullmatch(USERNAME, username):
        raise HTTPException(422, "Invalid Chess.com username")
    try:
        with chess_client() as client:
            profile = fetch_json(client, username.lower())
        return {"username": profile.get("username", username)}
    except ValueError as exc:
        raise HTTPException(404, str(exc)) from exc
    except (httpx.HTTPError, ValueError) as exc:
        raise HTTPException(502, "Chess.com could not be reached") from exc


@router.get("/games")
def games(account_id: int | None = None, colour: str | None = None, outcome: str | None = None,
          source: str | None = None, search: str = "", after: date | None = None, before: date | None = None,
          min_rating: int | None = Query(None, ge=0), max_rating: int | None = Query(None, ge=0),
          offset: int = Query(0, ge=0), limit: int = Query(30, ge=1, le=100),
          db: Session = Depends(get_db)):
    perspective = func.coalesce(AccountGame.colour, Game.owner_colour)
    result = func.coalesce(AccountGame.outcome, Game.owner_outcome)
    query = select(Game, AccountGame, ChessAccount).outerjoin(AccountGame, AccountGame.game_id == Game.id).outerjoin(
        ChessAccount, ChessAccount.id == AccountGame.account_id).where(
        (Game.source != "bot") | (Game.owner_outcome != "playing") | Game.owner_outcome.is_(None))
    if account_id is not None:
        query = query.where(AccountGame.account_id == account_id)
    if source in ("chesscom", "pgn", "bot"):
        query = query.where(Game.source == source)
    if colour in ("white", "black"):
        query = query.where(perspective == colour)
    if outcome in ("win", "loss", "draw"):
        query = query.where(result == outcome)
    if after:
        query = query.where(Game.played_at >= datetime.combine(after, day_time.min))
    if before and before < date.max:
        query = query.where(Game.played_at < datetime.combine(before + timedelta(days=1), day_time.min))
    rating = case((perspective == "white", Game.white_rating), else_=Game.black_rating)
    if min_rating is not None:
        query = query.where(rating >= min_rating)
    if max_rating is not None:
        query = query.where(rating <= max_rating)
    if search.strip():
        term = "%" + search.strip().replace("!", "!!").replace("%", "!%").replace("_", "!_") + "%"
        query = query.where((Game.white.like(term, escape="!")) | (Game.black.like(term, escape="!")) |
                            (Game.opening.like(term, escape="!")))
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    rows = db.execute(query.order_by(Game.played_at.desc(), Game.id.desc()).offset(offset).limit(limit)).all()
    analyses = {run.game_id: run for run in db.scalars(select(GameAnalysis).where(
        GameAnalysis.game_id.in_([g.id for g, _, _ in rows])))}
    statuses = {game_id: run.status for game_id, run in analyses.items()}
    completed_ids = [game_id for game_id, run in analyses.items() if engine_ready(run)]
    label_counts = defaultdict(dict)
    if completed_ids:
        for game_id, side, label, count in db.execute(
            select(GameAnalysis.game_id, AnalyzedMove.colour, AnalyzedMove.label, func.count())
            .join(AnalyzedMove, AnalyzedMove.analysis_id == GameAnalysis.id)
            .where(GameAnalysis.game_id.in_(completed_ids))
            .group_by(GameAnalysis.game_id, AnalyzedMove.colour, AnalyzedMove.label)
        ):
            label_counts[(game_id, side)][label] = count
    rapid = rapid_changes(db) if any(g.source == "chesscom" for g, _, _ in rows) else {}
    gambit = gambit_changes(db) if any(g.source == "bot" for g, _, _ in rows) else {}
    return {"total": total, "games": [
        {"id": g.id, "analysis_status": statuses.get(g.id), "analysis_ready": engine_ready(analyses.get(g.id)), "account_id": a.id if a else None, "username": a.username if a else None,
         "source": g.source, "played_at": g.played_at,
         "white": g.white, "black": g.black, "white_rating": g.white_rating, "black_rating": g.black_rating,
         "colour": link.colour if link else g.owner_colour, "outcome": link.outcome if link else g.owner_outcome,
         "accuracy": accuracy_from_counts(label_counts.get((g.id, link.colour if link else g.owner_colour), {}))
                     if g.id in completed_ids else None,
         "opening": g.opening, "rated": g.rated, "time_control": g.time_control, "url": g.url,
         **game_metrics(g, link, rapid, gambit)}
        for g, link, a in rows
    ]}


class PgnImport(BaseModel):
    pgn: str = Field(min_length=1, max_length=200_000)
    colour: str = Field(pattern=r"^(white|black)$")


@router.post("/games/import-pgn")
def import_pgn(body: PgnImport, db: Session = Depends(get_db)):
    stream = io.StringIO(body.pgn)
    game = chess.pgn.read_game(stream)
    if not game or game.errors or not list(game.mainline_moves()) or chess.pgn.read_game(stream):
        raise HTTPException(422, "Provide one valid PGN game")
    if not game.board().is_valid() or game.board().chess960:
        raise HTTPException(422, "Unsupported starting position")
    key = hashlib.sha256(("pgn:" + body.pgn.strip()).encode()).hexdigest()
    existing = db.scalar(select(Game).where(Game.source_key == key))
    if existing:
        return {"id": existing.id, "created": False}
    h = game.headers
    result = h.get("Result", "*")
    white_result = "win" if result == "1-0" else "loss" if result == "0-1" else "draw" if result == "1/2-1/2" else "unknown"
    black_result = "win" if result == "0-1" else "loss" if result == "1-0" else white_result
    try:
        played = datetime.strptime(h.get("UTCDate", h.get("Date", "")), "%Y.%m.%d")
    except ValueError:
        played = utcnow()
    def rating(name):
        try:
            return int(h.get(name, ""))
        except ValueError:
            return None
    saved = Game(source_key=key, source="pgn", url=None, pgn=body.pgn, played_at=played,
                 white=h.get("White", "White")[:64], black=h.get("Black", "Black")[:64],
                 white_rating=rating("WhiteElo"), black_rating=rating("BlackElo"),
                 white_result=white_result, black_result=black_result,
                 time_control=h.get("TimeControl", "")[:64], rated=False,
                 opening=h.get("Opening", "")[:255] or None, owner_colour=body.colour,
                 owner_outcome=(white_result if body.colour == "white" else black_result))
    db.add(saved)
    db.flush()
    db.add(Activity(event_key="pgn:" + str(saved.id), kind="import", count=1, details={"game_id": saved.id}))
    db.commit()
    return {"id": saved.id, "created": True}


@router.get("/games/{game_id}")
def game_detail(game_id: int, db: Session = Depends(get_db)):
    game = db.get(Game, game_id)
    if not game:
        raise HTTPException(404, "Game not found")
    link = db.scalar(select(AccountGame).where(AccountGame.game_id == game.id).order_by(AccountGame.account_id))
    return {"id": game.id, "pgn": game.pgn, "url": game.url, "source": game.source,
            "colour": link.colour if link else game.owner_colour,
            "white": game.white, "black": game.black, "played_at": game.played_at}

class ActivityRequest(BaseModel):
    session_id: str = Field(pattern=r"^[a-f0-9-]{36}$")
    kind: str = Field(pattern=r"^analysis$")


@router.post("/activity")
def record_activity(body: ActivityRequest, db: Session = Depends(get_db)):
    key = body.kind + ":" + body.session_id
    if not db.scalar(select(Activity).where(Activity.event_key == key)):
        db.add(Activity(event_key=key, kind=body.kind, details={}))
        from sqlalchemy.exc import IntegrityError
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
    return {"recorded": True}


# Only user actions belong in the activity calendar. Internal caches and imports
# remain stored for their respective features.
ACTIVITY_ACTION_KINDS = (
    "analysis", "game_review", "coach_lesson", "coach_review", "coach_practice",
    "bot_game", "general_puzzle_solved", "notation_puzzle_solved",
    "learning_lesson_completed", "opening_lesson_completed", "opening_challenge_completed",
    "endgame_lesson_completed", "endgame_challenge_completed", "pattern_completed",
)


@router.get("/activity")
def activity(db: Session = Depends(get_db)):
    from datetime import timedelta
    ist_offset = timedelta(hours=5, minutes=30)
    today_ist = (utcnow() + ist_offset).date()
    since = datetime.combine(today_ist - timedelta(days=89), day_time.min) - ist_offset
    events = db.scalars(select(Activity).where(Activity.occurred_at >= since,
                                              Activity.kind.in_(ACTIVITY_ACTION_KINDS)).order_by(Activity.occurred_at))
    days = {}
    for event in events:
        day = (event.occurred_at + ist_offset).date().isoformat()
        counts = days.setdefault(day, {})
        counts[event.kind] = counts.get(event.kind, 0) + event.count
    return {"days": days}
