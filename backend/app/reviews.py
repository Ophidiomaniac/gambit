from app.review_jobs import dispatch_review
from app.review_capacity import coach_slot
from app.review_state import engine_ready
from collections import defaultdict
import io
import os
import threading
import logging
from concurrent.futures import ThreadPoolExecutor, as_completed
from types import SimpleNamespace

import chess
import chess.engine
from ml.endgames import syzygy
import chess.pgn
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import case, delete, func, select
from sqlalchemy.orm import Session

from app.classification import CLASSIFIER_VERSION, classify, score_data, accuracy_percent
from app.database import get_db
from app.models import Activity, AnalyzedMove, Game, GameAnalysis, utcnow
from app.study_models import BoardObservation, CoachPosition, StudyLine
from ml.coaching import ratings, study, adaptive, board_insights
from ml.coaching.learner import owner_colour
from app.review_pipeline import analyse_game, worker_count
from app import review_progress

router = APIRouter(prefix="/api/reviews", tags=["reviews"])
MODES = {
    "quick": {"seconds": None, "depth": 18, "multipv": 3},
    "standard": {"seconds": None, "depth": 20, "multipv": 3},
    "deep": {"seconds": None, "depth": 23, "multipv": 3},
}


@router.get("/notifications")
def review_notifications(after: int | None = None):
    return review_progress.notifications(after)


@router.get("/statuses")
def review_statuses(ids: str, db: Session = Depends(get_db)):
    try:
        game_ids = [int(value) for value in ids.split(",") if value]
    except ValueError:
        raise HTTPException(422, "Invalid game IDs")
    if len(game_ids) > 100:
        raise HTTPException(422, "Too many game IDs")
    runs = db.scalars(select(GameAnalysis).where(GameAnalysis.game_id.in_(game_ids)))
    return {str(run.game_id): {"status": run.status, "ready": engine_ready(run)} for run in runs}


class ReviewRequest(BaseModel):
    mode: str = Field(default="deep", pattern=r"^(quick|standard|deep)$")
    depth: int | None = Field(default=None, ge=18, le=32)
    coach_mode: str = Field(default="board", pattern=r"^(board|hybrid|llm)$")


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
    if len(board.piece_map()) <= 7:
        engine.configure(syzygy.engine_options(engine, {"Threads": 1, "Hash": 64}, board))
    count = min(settings["multipv"], board.legal_moves.count())
    limit = chess.engine.Limit(time=settings["seconds"], depth=settings["depth"])
    on_depth = settings.get("_on_depth")
    if on_depth:
        with engine.analysis(board, limit, multipv=count, game=run_id) as search:
            reported = 0
            for info in search:
                depth = info.get("depth", 0)
                if depth > reported:
                    reported = depth
                    on_depth(depth)
            infos = search.multipv
    else:
        infos = engine.analyse(board, limit, multipv=count, game=run_id)
    if settings["seconds"] is None and (not infos or infos[0].get("depth", 0) < adaptive.MIN_REVIEW_DEPTH):
        raise ValueError("Stockfish did not reach the minimum review depth of 18")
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
    cancel = review_progress.cancellation(run_id) or review_progress.register_cancel(run_id)
    try:
        cancel.check()
        with Session(db_engine) as db:
            run = db.get(GameAnalysis, run_id)
            game = db.get(Game, run.game_id)
            board, moves = parse_game(game.pgn)
            from ml.coaching.piece_activity import unmoved_positions
            unmoved_by_ply = unmoved_positions(board, moves)
            settings = dict(run.settings)
            settings["mode"] = run.mode
            settings.setdefault("coach_mode", "board")
            run.status = "running"
            run.total = len(moves)
            run.settings = {**run.settings, "phase": "engine"}
            colour = owner_colour(db, game)
            db.commit()
            futures = {}
            from app import board_observations
            insight_futures = {}
            from ml.human import maia
            from ml.coaching import human_steps
            insight_rating = human_steps.current_rating(db) if colour and maia.status()["available"] else None
            progress = review_progress.start(run_id)
            coach_workers = worker_count("GAMBIT_COACH_WORKERS", 16, 24)
            format_workers = worker_count("GAMBIT_FORMAT_WORKERS", 4, 24)
            with ThreadPoolExecutor(max_workers=coach_workers, thread_name_prefix="coach-inference") as coaches, \
                 ThreadPoolExecutor(max_workers=format_workers, thread_name_prefix="coach-format") as formatters:
                def formatted(future):
                    try:
                        if future.result():
                            progress.finish_coach()
                    except Exception:
                        logging.getLogger(__name__).exception("Coach formatting failed for review %s", run_id)
                def inferred(future, ply):
                    if cancel.event.is_set():
                        return
                    try:
                        payload = future.result()
                        progress.finish_inference()
                        def format_if_active():
                            cancel.check()
                            with coach_slot("format", cancel):
                                return study.format_explanation(payload)
                        output = formatters.submit(format_if_active)
                        futures[output] = ply
                        output.add_done_callback(formatted)
                    except Exception:
                        logging.getLogger(__name__).exception("Coach inference failed for review %s ply %s", run_id, ply)
                def on_move(row, following):
                    cancel.check()
                    progress.classify()
                    if row.label.lower() not in study.COACHED_LABELS:
                        return
                    snapshot = SimpleNamespace(**{key: getattr(row, key) for key in (
                        "ply", "fen_before", "fen_after", "san", "uci", "colour", "move_number",
                        "before_score", "after_score", "lines", "after_lines", "label", "cp_loss", "forced")})
                    snapshot.unmoved = unmoved_by_ply[row.ply - 1]
                    progress.queue_insight()
                    observation = board_observations.submit(snapshot, colour, insight_rating, cancel)
                    insight_futures[observation] = row.ply
                    def insight_done(f):
                        if not f.cancelled() and f.exception() is None:
                            progress.finish_insight()
                    observation.add_done_callback(insight_done)
                    if board_insights.use_language_model(settings.get("coach_mode", "board"), row):
                        progress.queue_coach()
                        def infer_if_active(snapshot=snapshot):
                            cancel.check()
                            with coach_slot("inference", cancel):
                                return study.infer_explanation(snapshot, colour)
                        future = coaches.submit(infer_if_active)
                        future.add_done_callback(lambda f, ply=row.ply: inferred(f, ply))
                rows, stats = analyse_game(board, moves, settings, run_id, evaluate, on_move, progress.scan,
                                           cancellation=cancel, on_depth=progress.depth)
                cancel.check()
                # Keep the previous review intact until the new engine results are ready.
                clear_generated(db, run_id)
                db.execute(delete(AnalyzedMove).where(AnalyzedMove.analysis_id == run_id))
                db.add_all(rows)
                run.completed = len(moves)
                run.status = "running"
                run.finished_at = utcnow()
                run.engine = stats["engine"]
                run.settings = {**run.settings, "study_built": False, "phase": "coaching",
                                "record_review": True, "adaptive": stats}
                db.commit()
                # The engine can finish while observations are still being prepared.
                # Publish each completed observation without blocking the other workers.
                for future in as_completed(insight_futures):
                    cancel.check()
                    data = future.result()
                    db.add(BoardObservation(analysis_id=run_id, ply=insight_futures[future],
                                            version=board_observations.VERSION, data=data))
                    db.commit()
                study.build_positions(db, run_id)
                study.mark_board_ready(db, run_id, run.settings.get("coach_mode", "board"))
                run.settings = {**run.settings, "study_built": True}
                db.commit()
                # Drain inference callbacks before taking the final set of formatting futures.
                coaches.shutdown(wait=True)
                for future in as_completed(futures):
                    cancel.check()
                    ply = futures[future]
                    try:
                        result = future.result()
                        position = db.get(CoachPosition, (run_id, ply))
                        if position and study.apply_explanation(position, rows[ply - 1], result):
                            db.commit()
                    except Exception:
                        db.rollback()
                        logging.getLogger(__name__).exception("Pipeline coach failed for review %s ply %s", run_id, ply)
            cancel.check()
            finish_coaching(run_id, db_engine, record_review=True, cancel=cancel)
    except Exception as exc:
        if cancel.event.is_set():
            return
        with Session(db_engine) as db:
            run = db.get(GameAnalysis, run_id)
            if run:
                has_previous = db.scalar(select(AnalyzedMove.ply).where(AnalyzedMove.analysis_id == run_id).limit(1))
                run.status = ("coach_failed" if run.settings.get("phase") == "coaching"
                              else "complete" if has_previous else "failed")
                run.error = str(exc)[:500]
                run.finished_at = utcnow()
                db.commit()
    finally:
        finish_review_job(run_id, db_engine)


def finish_review_job(run_id, bind):
    try:
        cancelled = review_progress.finish_cancel(run_id)
        if cancelled:
            # Delete all analysis-owned data before marking the job cancelled.
            from ml.coaching.models import CoachThread, CoachMessage, CoachLesson
            with Session(bind) as db:
                threads = select(CoachThread.id).where(CoachThread.analysis_id == run_id)
                db.execute(delete(CoachLesson).where(CoachLesson.thread_id.in_(threads)))
                db.execute(delete(CoachMessage).where(CoachMessage.thread_id.in_(threads)))
                db.execute(delete(CoachThread).where(CoachThread.analysis_id == run_id))
                db.execute(delete(BoardObservation).where(BoardObservation.analysis_id == run_id))
                db.execute(delete(CoachPosition).where(CoachPosition.analysis_id == run_id))
                db.execute(delete(StudyLine).where(StudyLine.analysis_id == run_id))
                db.execute(delete(AnalyzedMove).where(AnalyzedMove.analysis_id == run_id))
                run = db.get(GameAnalysis, run_id)
                if run:
                    run.status, run.completed, run.total, run.error = "cancelled", 0, 0, None
                    run.engine = None
                    run.finished_at = None
                    run.settings = {"phase": "cancelled"}
                db.commit()
        if not cancelled:
            with Session(bind) as db:
                run = db.get(GameAnalysis, run_id)
                if run and run.status == "complete" and not run.error:
                    game = db.get(Game, run.game_id)
                    if game:
                        opponent = game.black if (owner_colour(db, game) or game.owner_colour) == "white" else game.white
                        review_progress.notify_complete(run_id, opponent)
    finally:
        review_progress.remove(run_id)


@router.post("/{run_id}/cancel", status_code=202)
def cancel_review(run_id: int, db: Session = Depends(get_db)):
    run = db.get(GameAnalysis, run_id)
    if not run:
        raise HTTPException(404, "Review not found")
    if run.status not in ("pending", "running") or not review_progress.request_cancel(run_id):
        raise HTTPException(409, "Review is no longer running")
    return {"id": run_id, "status": "cancelling"}


def finish_coaching(run_id, bind, record_review=False, cancel=None):
    """Complete coaching before publishing a review. Saved engine work survives a retry."""
    try:
        if cancel: cancel.check()
        with Session(bind) as db:
            run = db.get(GameAnalysis, run_id)
            if not run:
                return
            from app import board_observations
            board_observations.prepare_missing(db, run_id, review_progress.current(run_id), cancel)
            study.build_positions(db, run_id)
            study.mark_board_ready(db, run_id, run.settings.get("coach_mode", "llm"))
            run.settings = {**run.settings, "study_built": True, "phase": "coaching"}
            db.commit()
            finished_at = run.finished_at
        for _ in range(2):
            if cancel: cancel.check()
            with Session(bind) as db:
                counts = coaching_progress(db, run_id)
            live = review_progress.current(run_id)
            if live:
                with Session(bind) as db:
                    classified = db.scalar(select(func.count()).select_from(AnalyzedMove)
                                           .where(AnalyzedMove.analysis_id == run_id))
                live.classifications_ready(classified or 0)
                live.restart_coaching(counts["total"], counts["completed"])
            study.refine(run_id, finished_at, bind, strict=True, progress=live, cancel=cancel)
            if cancel: cancel.check()
            with Session(bind) as db:
                pending = db.scalar(select(func.count()).select_from(CoachPosition).where(
                    CoachPosition.analysis_id == run_id, CoachPosition.model == "board-rules",
                    CoachPosition.ply.in_(study.coached_plies(run_id))))
            if not pending:
                break
        if cancel: cancel.check()
        with Session(bind) as db:
            run = db.get(GameAnalysis, run_id)
            if pending:
                run.status = "coach_failed"
                run.error = f"Coach could not finish {pending} explanations. Retry coaching to keep the saved engine analysis."
            else:
                run.status, run.error = "complete", None
                run.settings = {**run.settings, "phase": "complete"}
                if record_review or run.settings.get("record_review"):
                    key = "review:" + str(run_id) + ":" + run.finished_at.strftime("%Y%m%d%H%M%S%f")
                    if not db.scalar(select(Activity.id).where(Activity.event_key == key)):
                        db.add(Activity(event_key=key, kind="game_review", count=1,
                                        details={"game_id": run.game_id, "analysis_id": run_id}))
            db.commit()
            if not pending:
                prepare_study(db, run)
                from ml.coaching import retention
                retention.enforce(db)
    except review_progress.ReviewCancelled:
        raise
    except Exception as exc:
        with Session(bind) as db:
            run = db.get(GameAnalysis, run_id)
            if run:
                run.status, run.error = "coach_failed", "Coach preparation failed. Retry coaching to keep the saved engine analysis."
                db.commit()


def retry_coaching_task(run_id, bind):
    cancel = review_progress.cancellation(run_id)
    review_progress.start(run_id)
    try:
        finish_coaching(run_id, bind, cancel=cancel)
    except review_progress.ReviewCancelled:
        pass
    finally:
        finish_review_job(run_id, bind)


def prepare_board_task(run_id, bind):
    cancel = review_progress.cancellation(run_id)
    progress = review_progress.start(run_id)
    try:
        from app.board_observations import prepare_missing
        with Session(bind) as db:
            run = db.get(GameAnalysis, run_id)
            prepare_missing(db, run_id, progress, cancel)
            run.status, run.error = "complete", None
            run.settings = {**run.settings, "phase": "complete"}
            db.commit()
    except review_progress.ReviewCancelled:
        # Preparing an older review must never discard its saved engine work.
        with Session(bind) as db:
            run = db.get(GameAnalysis, run_id)
            if run:
                run.status, run.error = "complete", None
                run.settings = {**run.settings, "phase": "complete"}
                db.commit()
    except Exception:
        logging.getLogger(__name__).exception("Board preparation failed for %s", run_id)
        with Session(bind) as db:
            run = db.get(GameAnalysis, run_id)
            if run:
                run.status, run.error = "coach_failed", "Board preparation failed. Retry coaching."
                db.commit()
    finally:
        review_progress.finish_cancel(run_id)
        review_progress.remove(run_id)


@router.post("/{run_id}/board/prepare", status_code=202)
def prepare_board(run_id: int, tasks: BackgroundTasks, db: Session = Depends(get_db)):
    run = db.get(GameAnalysis, run_id)
    if not run or not engine_ready(run):
        raise HTTPException(404, "Completed engine analysis not found")
    if run.status not in ("complete", "coach_failed") or not review_progress.try_register_cancel(run_id):
        raise HTTPException(409, "Review is already running")
    try:
        run.status, run.error = "running", None
        run.settings = {**run.settings, "phase": "coaching", "study_built": True}
        db.commit()
        result = run_data(run)
        tasks.add_task(dispatch_review, prepare_board_task, run_id, db.get_bind())
        return result
    except Exception:
        review_progress.finish_cancel(run_id)
        db.rollback()
        raise


@router.post("/{run_id}/coach/prepare", status_code=202)
def prepare_coaching(run_id: int, tasks: BackgroundTasks, db: Session = Depends(get_db)):
    run = db.get(GameAnalysis, run_id)
    if not run:
        raise HTTPException(404, "Review not found")
    if run.status not in ("complete", "coach_failed"):
        raise HTTPException(409, "Review is already running")
    if not review_progress.try_register_cancel(run_id):
        raise HTTPException(409, "This game is already being analyzed")
    try:
        if not db.scalar(select(AnalyzedMove.ply).where(AnalyzedMove.analysis_id == run_id).limit(1)):
            raise HTTPException(409, "No saved engine analysis")
        # Older reviews may contain rule-based or verified-line placeholders.
        from sqlalchemy import update
        db.execute(update(CoachPosition).where(CoachPosition.analysis_id == run_id,
                   CoachPosition.model == "verified-line").values(model="board-rules"))
        run.status, run.error = "running", None
        run.finished_at = run.finished_at or utcnow()
        run.settings = {**run.settings, "phase": "coaching"}
        db.commit()
        result = run_data(run)
        tasks.add_task(dispatch_review, retry_coaching_task, run_id, db.get_bind())
        return result
    except Exception:
        review_progress.finish_cancel(run_id)
        db.rollback()
        raise



def run_data(run):
    data = {k: getattr(run, k) for k in ("id", "game_id", "version", "status", "mode", "engine",
                                         "completed", "total", "error", "created_at", "finished_at", "settings")}
    token = review_progress.cancellation(run.id)
    if token and token.event.is_set():
        data["status"] = "cancelling"
    progress = review_progress.get(run.id) if run.status == "running" else None
    if progress:
        data["completed"] = progress["scanned"]
        data["settings"] = {**data["settings"], **{k: v for k, v in progress.items() if k != "scanned"}}
    return data


def clear_generated(db, run_id):
    db.execute(delete(BoardObservation).where(BoardObservation.analysis_id == run_id))
    db.execute(delete(CoachPosition).where(CoachPosition.analysis_id == run_id))
    db.execute(delete(StudyLine).where(StudyLine.analysis_id == run_id, StudyLine.kind != "user"))



def prepare_study(db, run):
    if run.status == "complete" and not run.settings.get("study_built"):
        # Polling requests can arrive together. Re-read the locked row before
        # building, and commit the generated lines and flag in one transaction.
        run = db.scalar(select(GameAnalysis).where(GameAnalysis.id == run.id)
                        .with_for_update().execution_options(populate_existing=True))
        if run.status == "complete" and not run.settings.get("study_built"):
            study.build_positions(db, run.id)
            run.settings = {**run.settings, "study_built": True}
        db.commit()
    if run.status == "complete":
        if not run.settings.get("rating_recorded"):
            ratings.game_event(db, run)
            run.settings = {**run.settings, "rating_recorded": True}
            db.commit()



@router.get("/games/{game_id}")
def list_reviews(game_id: int, db: Session = Depends(get_db)):
    if not db.get(Game, game_id):
        raise HTTPException(404, "Game not found")
    run = db.scalar(select(GameAnalysis).where(GameAnalysis.game_id == game_id))
    if not run:
        return []
    if run.status in ("pending", "running") and not review_progress.cancellation(run.id):
        has_previous = db.scalar(select(AnalyzedMove.ply).where(AnalyzedMove.analysis_id == run.id).limit(1))
        run.status, run.error = (("coach_failed", "Coach preparation was interrupted. Retry coaching.")
                                if run.settings.get("phase") == "coaching"
                                else (("complete" if has_previous else "failed"), "Review interrupted by restart"))
        db.commit()
    return [run_data(run)]


@router.post("/games/{game_id}", status_code=202)
def start_review(game_id: int, body: ReviewRequest, tasks: BackgroundTasks, db: Session = Depends(get_db)):
    game = db.get(Game, game_id)
    if not game:
        raise HTTPException(404, "Game not found")
    try:
        _, moves = parse_game(game.pgn)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    claimed = None
    try:
        # Serialize starts for this game while allowing other games to start.
        db.execute(select(Game.id).where(Game.id == game_id).with_for_update())
        run = db.scalar(select(GameAnalysis).where(GameAnalysis.game_id == game_id))
        if not run:
            run = GameAnalysis(game_id=game_id, version=1, mode=body.mode, settings={})
            db.add(run)
            db.flush()
        if not review_progress.try_register_cancel(run.id):
            raise HTTPException(409, "This game is already being analyzed")
        claimed = run.id
        run.status, run.mode, run.total, run.completed, run.error = "pending", body.mode, len(moves), 0, None
        run.settings = {**MODES[body.mode], "classifier": CLASSIFIER_VERSION, "coach_mode": body.coach_mode}
        if body.depth is not None:
            run.settings = {**run.settings, "depth": body.depth, "requested_depth": body.depth}
        db.commit()
        result = run_data(run)
        tasks.add_task(dispatch_review, run_review, run.id, db.get_bind())
        return result
    except Exception:
        if claimed is not None:
            review_progress.finish_cancel(claimed)
        db.rollback()
        raise



def coaching_progress(db, run_id):
    total, completed = db.execute(select(
        func.count(CoachPosition.ply),
        func.count(case((CoachPosition.model.notin_(("board-rules", "verified-line")), 1)))
    ).where(CoachPosition.analysis_id == run_id, CoachPosition.ply.in_(study.coached_plies(run_id)))).one()
    return {"completed": completed, "total": total}


@router.get("/{run_id}")
def review_detail(run_id: int, db: Session = Depends(get_db)):
    run = db.get(GameAnalysis, run_id)
    if not run:
        raise HTTPException(404, "Review not found")
    if run.status in ("pending", "running") and not review_progress.cancellation(run.id):
        has_previous = db.scalar(select(AnalyzedMove.ply).where(AnalyzedMove.analysis_id == run.id).limit(1))
        run.status, run.error = (("coach_failed", "Coach preparation was interrupted. Retry coaching.")
                                if run.settings.get("phase") == "coaching"
                                else (("complete" if has_previous else "failed"), "Review interrupted by restart"))
        db.commit()
    result = run_data(run)
    if run.settings.get("phase") == "coaching" and run.settings.get("study_built"):
        result["coach_progress"] = coaching_progress(db, run_id)
    result["moves"] = []
    result["branches"] = []
    result["coaching"] = {}
    result["board_observations"] = {}
    if engine_ready(run):
        from app.board_observations import VERSION
        observations = list(db.scalars(select(BoardObservation).where(BoardObservation.analysis_id == run_id)))
        from ml.coaching.board_lesson import normalize_coach_data
        result["board_observations"] = {str(o.ply): normalize_coach_data(o.data) for o in observations}
        result["board_insights_outdated"] = any(o.version != VERSION for o in observations)
        prepare_study(db, run)
        result["branches"] = [study.line_data(line) for line in db.scalars(
            select(StudyLine).where(StudyLine.analysis_id == run_id).order_by(StudyLine.id))]
        from ml.coaching.exploration import plain_coach_text
        from ml.coaching.prompts import future_wording
        moves = list(db.scalars(select(AnalyzedMove).where(AnalyzedMove.analysis_id == run_id).order_by(AnalyzedMove.ply)))
        by_ply = {m.ply: m for m in moves}
        def display_coach_body(position, body):
            if position.model == "board-rules":
                return ""
            text = plain_coach_text(body, "Compare the moves and their continuations on the board.")
            move = by_ply.get(position.ply)
            if not move:
                return text
            facts = {"fen": move.fen_before, "after_fen": move.fen_after, "colour": move.colour,
                     "move": move.san, "lines": move.lines or [],
                     "reply": (move.after_lines or [None])[0]}
            return future_wording(text, facts)
        result["coaching"] = {str(p.ply): {"steps": [{**step, "body": display_coach_body(p, step["body"])}
            for step in p.steps], "model": p.model}
            for p in db.scalars(select(CoachPosition).where(CoachPosition.analysis_id == run_id,
                CoachPosition.ply.in_(study.coached_plies(run_id))))}
        result["coach_pending_plies"] = [
            m.ply for m in moves if m.label.lower() in study.COACHED_LABELS
            and (str(m.ply) not in result["coaching"]
                 or result["coaching"][str(m.ply)]["model"] == "board-rules")
        ]
        from ml.tactics.traits import stored_traits
        result["accuracy"] = {side: accuracy_percent(m.label for m in moves if m.colour == side)
                              for side in ("white", "black")}
        from ml.coaching.tactics import phase
        phase_labels = defaultdict(list)
        for move in moves:
            phase_labels[(move.colour, phase(chess.Board(move.fen_before)))].append(move.label)
        result["phase_accuracy"] = {
            side: {name: accuracy_percent(phase_labels[(side, name)])
                   for name in ("opening", "middlegame", "endgame")}
            for side in ("white", "black")
        }
        result["moves"] = [{**{k: getattr(m, k) for k in ("ply", "fen_before", "fen_after", "san", "uci", "colour",
            "move_number", "before_score", "after_score", "lines", "after_lines", "label", "cp_loss", "forced")},
            "traits": stored_traits(m.fen_before, m.uci, " ".join((m.after_lines or [{}])[0].get("uci") or []))} for m in moves]
    return result


@router.get("/{run_id}/insights/{ply}")
def review_board_insights(run_id: int, ply: int, human: bool = False, board_only: bool = False, db: Session = Depends(get_db)):
    from ml.coaching.service import CoachError
    from ml.coaching import review_chat
    try:
        moves = review_chat.review_moves(db, run_id)
        move = next((m for m in moves if m.ply == ply), None)
        if not move:
            raise CoachError(404, "Move not found")
        run = db.get(GameAnalysis, run_id)
        if move.label.lower() not in study.COACHED_LABELS:
            return {"steps": [], "use_llm": False, "human_available": False}
        mode = (run.settings or {}).get("coach_mode", "board")
        use_llm = (not board_only and move.colour == owner_colour(db, db.get(Game, run.game_id))
                   and board_insights.use_language_model(mode, move))
        if use_llm:
            return {"steps": [], "use_llm": True, "human_available": False}
        from app.board_observations import VERSION
        cached = db.get(BoardObservation, (run_id, ply))
        if cached:
            from ml.coaching.board_lesson import normalize_coach_data
            return normalize_coach_data(cached.data)
        return {"steps": [], "use_llm": False, "human_available": False, "preparing": True}
    except CoachError as exc:
        raise HTTPException(exc.status, str(exc)) from exc


class ChatResolve(BaseModel):
    selected_ply: int = Field(ge=0, le=500)
    question: str = Field(min_length=1, max_length=1200)


class ChatRequest(ChatResolve):
    history: list[dict] = Field(default_factory=list, max_length=12)


@router.post("/{run_id}/chat/resolve")
def resolve_review_chat(run_id: int, body: ChatResolve, db: Session = Depends(get_db)):
    from ml.coaching.service import CoachError
    from ml.coaching import review_chat
    try:
        moves = review_chat.review_moves(db, run_id)
        ply = review_chat.resolve(moves, body.selected_ply, body.question)
        move = next(m for m in moves if m.ply == ply)
        choices = board_insights.review_insights(move)
        return {"ply": ply, "label": str(move.move_number) + ("... " if move.colour == "black" else ". ") + move.san,
                "lines": [{"title": o["title"], "moves": o["moves"]}
                          for o in choices["played"] + choices["alternatives"]]}
    except CoachError as exc:
        raise HTTPException(exc.status, str(exc)) from exc


@router.post("/{run_id}/chat")
def review_chat_stream(run_id: int, body: ChatRequest, db: Session = Depends(get_db)):
    from fastapi.responses import StreamingResponse
    from app.coach_stream import events
    from ml.coaching.service import CoachError
    from ml.coaching import review_chat
    try:
        moves = review_chat.review_moves(db, run_id)
        ply = review_chat.resolve(moves, body.selected_ply, body.question)
        history = [{"role": h["role"], "content": str(h.get("content", ""))[:1400]}
                   for h in body.history if h.get("role") in ("user", "assistant")]
        data, _ = review_chat.focus_data(moves, ply, body.question, history)
    except CoachError as exc:
        raise HTTPException(exc.status, str(exc)) from exc
    return StreamingResponse(events(review_chat.stream(data)), media_type="application/x-ndjson",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
