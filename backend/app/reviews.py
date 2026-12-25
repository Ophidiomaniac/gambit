import io
import os
import threading

import chess
import chess.engine
import chess.pgn
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.classification import CLASSIFIER_VERSION, classify, score_data
from app.database import get_db
from app.models import Activity, AnalyzedMove, Game, GameAnalysis, utcnow

router = APIRouter(prefix="/api/reviews", tags=["reviews"])
review_lock = threading.Lock()
MODES = {
    "quick": {"seconds": .12, "depth": 14, "multipv": 3},
    "standard": {"seconds": .4, "depth": 18, "multipv": 3},
    "deep": {"seconds": 1.0, "depth": 22, "multipv": 3},
}


class ReviewRequest(BaseModel):
    mode: str = Field(default="standard", pattern=r"^(quick|standard|deep)$")


def parse_game(pgn):
    game = chess.pgn.read_game(io.StringIO(pgn))
    if not game or game.errors or not game.board().is_valid() or game.board().chess960:
        raise ValueError("Invalid or unsupported PGN")
    moves = list(game.mainline_moves())
    if not moves or len(moves) > 500:
        raise ValueError("Review requires a game with 1 to 500 plies")
    return game.board(), moves


def evaluate(engine, board, settings, run_id):
    outcome = board.outcome()
    if outcome:
        if outcome.winner is None:
            score = chess.engine.Cp(0)
        else:
            score = chess.engine.MateGiven if outcome.winner == chess.WHITE else chess.engine.Mate(0)
        return score_data(chess.engine.PovScore(score, chess.WHITE)), []
    count = min(settings["multipv"], board.legal_moves.count())
    infos = engine.analyse(board, chess.engine.Limit(time=settings["seconds"], depth=settings["depth"]),
                           multipv=count, game=run_id)
    lines = []
    for info in infos:
        cursor = board.copy()
        san, uci = [], []
        for move in info.get("pv", [])[:12]:
            if move not in cursor.legal_moves:
                break
            san.append(cursor.san(move))
            uci.append(move.uci())
            cursor.push(move)
        lines.append({**score_data(info["score"]), "depth": info.get("depth"), "san": san, "uci": uci})
    return ({k: lines[0][k] for k in ("cp", "mate", "numeric", "white_probability")}, lines) if lines else (None, [])


def run_review(run_id, db_engine):
    try:
        with Session(db_engine) as db:
            run = db.get(GameAnalysis, run_id)
            game = db.get(Game, run.game_id)
            board, moves = parse_game(game.pgn)
            settings = dict(run.settings)
            run.status = "running"
            run.total = len(moves)
            db.commit()
            rows = []
            with chess.engine.SimpleEngine.popen_uci(os.environ.get("STOCKFISH_PATH", "/usr/games/stockfish"), timeout=15) as engine:
                engine.configure({"Threads": 1, "Hash": 64})
                run.engine = engine.id.get("name", "Stockfish")[:128]
                before, lines = evaluate(engine, board, settings, run_id)
                for ply, move in enumerate(moves, 1):
                    if move not in board.legal_moves or before is None:
                        raise ValueError("Illegal game continuation")
                    fen, san, colour, number = board.fen(), board.san(move), board.turn, board.fullmove_number
                    label_lines = lines
                    board.push(move)
                    after, next_lines = evaluate(engine, board, settings, run_id)
                    if after is None:
                        raise ValueError("Engine returned no evaluation")
                    # Classification uses the position before the played move.
                    before_board = chess.Board(fen)
                    label, loss, forced = classify(before_board, move, before, after, label_lines)
                    rows.append(AnalyzedMove(analysis_id=run_id, ply=ply, fen_before=fen, fen_after=board.fen(),
                        san=san, uci=move.uci(), colour="white" if colour else "black", move_number=number,
                        before_score=before, after_score=after, lines=label_lines, label=label, cp_loss=loss, forced=forced))
                    before, lines = after, next_lines
                    if ply % 5 == 0:
                        run.completed = ply
                        db.commit()
            db.add_all(rows)
            run.completed = len(moves)
            run.status = "complete"
            run.finished_at = utcnow()
            db.add(Activity(event_key="review:" + str(run_id), kind="game_review", count=1,
                            details={"game_id": run.game_id, "analysis_id": run_id}))
            db.commit()
    except Exception as exc:
        with Session(db_engine) as db:
            run = db.get(GameAnalysis, run_id)
            if run:
                run.status = "failed"
                run.error = str(exc)[:500]
                run.finished_at = utcnow()
                db.commit()
    finally:
        review_lock.release()

def run_data(run):
    return {k: getattr(run, k) for k in ("id", "game_id", "version", "status", "mode", "engine",
                                         "completed", "total", "error", "created_at", "finished_at", "settings")}


@router.get("/games/{game_id}")
def list_reviews(game_id: int, db: Session = Depends(get_db)):
    if not db.get(Game, game_id):
        raise HTTPException(404, "Game not found")
    runs = list(db.scalars(select(GameAnalysis).where(GameAnalysis.game_id == game_id).order_by(GameAnalysis.version.desc())))
    if not review_lock.locked():
        for run in runs:
            if run.status in ("pending", "running"):
                run.status, run.error, run.finished_at = "failed", "Review interrupted by restart", utcnow()
        db.commit()
    return [run_data(run) for run in runs]


@router.post("/games/{game_id}", status_code=202)
def start_review(game_id: int, body: ReviewRequest, tasks: BackgroundTasks, db: Session = Depends(get_db)):
    game = db.get(Game, game_id)
    if not game:
        raise HTTPException(404, "Game not found")
    try:
        _, moves = parse_game(game.pgn)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    if not review_lock.acquire(blocking=False):
        raise HTTPException(409, "Another game review is running")
    try:
        for old in db.scalars(select(GameAnalysis).where(GameAnalysis.status.in_(["pending", "running"]))):
            old.status, old.error, old.finished_at = "failed", "Review interrupted by restart", utcnow()
        version = (db.scalar(select(func.max(GameAnalysis.version)).where(GameAnalysis.game_id == game_id)) or 0) + 1
        run = GameAnalysis(game_id=game_id, version=version, mode=body.mode, total=len(moves),
                           settings={**MODES[body.mode], "classifier": CLASSIFIER_VERSION})
        db.add(run)
        db.commit()
        result = run_data(run)
        tasks.add_task(run_review, run.id, db.get_bind())
        return result
    except Exception:
        review_lock.release()
        raise


@router.get("/{run_id}")
def review_detail(run_id: int, db: Session = Depends(get_db)):
    run = db.get(GameAnalysis, run_id)
    if not run:
        raise HTTPException(404, "Review not found")
    if run.status in ("pending", "running") and not review_lock.locked():
        run.status, run.error, run.finished_at = "failed", "Review interrupted by restart", utcnow()
        db.commit()
    result = run_data(run)
    result["moves"] = []
    if run.status == "complete":
        moves = db.scalars(select(AnalyzedMove).where(AnalyzedMove.analysis_id == run_id).order_by(AnalyzedMove.ply))
        result["moves"] = [{k: getattr(m, k) for k in ("ply", "fen_before", "fen_after", "san", "uci", "colour",
            "move_number", "before_score", "after_score", "lines", "label", "cp_loss", "forced")} for m in moves]
    return result
