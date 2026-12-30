import asyncio
from concurrent.futures import ThreadPoolExecutor
from app.coach_stream import events
from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.coach_api import call
from app.database import get_db
from app.models import Game, GameAnalysis
from ml.coaching import study, exploration, human_steps
from ml.coaching.learner import owner_colour

router = APIRouter(prefix="/api/reviews", tags=["study"])

# Engine work must not occupy FastAPI's shared worker threads used by
# lightweight board moves and position requests.
_exploration_workers = ThreadPoolExecutor(max_workers=2, thread_name_prefix="exploration")


class BranchRequest(BaseModel):
    root_ply: int = Field(ge=0, le=500)
    moves: list[str] = Field(min_length=1, max_length=200)
    title: str = Field(default="Exploration", max_length=120)
    annotations: list[dict] = Field(default_factory=list, max_length=200)


@router.post("/{analysis_id}/branches")
def save_branch(analysis_id: int, body: BranchRequest, db: Session = Depends(get_db)):
    return call(study.save_line, db, analysis_id, body.root_ply, body.moves, body.title, body.annotations)


class ExploreRequest(BaseModel):
    board_only: bool = False
    root_ply: int = Field(ge=0, le=500)
    moves: list[str] = Field(min_length=1, max_length=200)


@router.post("/{analysis_id}/explore")
async def explore(analysis_id: int, body: ExploreRequest, db: Session = Depends(get_db)):
    def run():
        _, before = exploration.resolve(db, analysis_id, body.root_ply, body.moves)
        data = exploration.context(before, body.moves[-1])
        return {k: data[k] for k in ("san", "lines", "label", "score")}
    return await asyncio.get_running_loop().run_in_executor(_exploration_workers, call, run)


@router.post("/{analysis_id}/explore/coach")
def explore_coach(analysis_id: int, body: ExploreRequest, db: Session = Depends(get_db)):
    def run():
        _, before = exploration.resolve(db, analysis_id, body.root_ply, body.moves)
        data = exploration.context(before, body.moves[-1])
        run = db.get(GameAnalysis, analysis_id)
        game = db.get(Game, run.game_id)
        learner_colour = owner_colour(db, game) if game else None
        return StreamingResponse(events(exploration.stream_comment(data, learner_colour)), media_type="application/x-ndjson",
                                 headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
    return call(run)


@router.post("/{analysis_id}/human-steps/{ply}")
def human_coach_steps(analysis_id: int, ply: int, db: Session = Depends(get_db)):
    return call(human_steps.ensure, db, analysis_id, ply)


@router.post("/{analysis_id}/human-steps/{ply}/explain/{index}")
def human_step_explain(analysis_id: int, ply: int, index: int, db: Session = Depends(get_db)):
    return StreamingResponse(events(call(human_steps.stream_step, db, analysis_id, ply, index)),
                             media_type="application/x-ndjson",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@router.post("/{analysis_id}/explore/insights")
def explore_insights(analysis_id: int, body: ExploreRequest, db: Session = Depends(get_db)):
    from ml.coaching import board_insights
    from types import SimpleNamespace
    import chess
    def run():
        _, before = exploration.resolve(db, analysis_id, body.root_ply, body.moves)
        board = chess.Board(before)
        move = chess.Move.from_uci(body.moves[-1])
        run = db.get(GameAnalysis, analysis_id)
        mode = (run.settings or {}).get("coach_mode", "board")
        from ml.coaching import board_lesson
        from ml.coaching.piece_activity import history_unmoved
        from app.models import Game
        from app.reviews import parse_game
        initial, played = parse_game(db.get(Game, run.game_id).pgn)
        history = [m.uci() for m in played[:body.root_ply]] + body.moves[:-1]
        unmoved = history_unmoved(initial.fen(), history, before)
        if body.board_only:
            return {"steps": board_lesson.exploration_lesson(before, move.uci(), None, unmoved), "use_llm": False}
        data = exploration.context(before, move.uci())
        use_llm = mode == "llm" and not body.board_only
        if mode == "hybrid" and not body.board_only:
            row = SimpleNamespace(fen_before=before, uci=move.uci(), label=data["label"] or "",
                                  lines=data["before_lines"], after_lines=data["lines"])
            use_llm = board_insights.use_language_model(mode, row)
        from ml.coaching import board_lesson
        return {"steps": [] if use_llm else board_lesson.exploration_lesson(before, move.uci(), data["label"], unmoved),
                "use_llm": use_llm}
    return call(run)
