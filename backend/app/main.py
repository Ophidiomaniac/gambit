import os
import subprocess
from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy import create_engine, text

from app.chess_api import close_short_engine, router as chess_router
from app import board_human_api, live_quality
from app.auth import AuthGate, router as auth_router
from app.library import router as library_router
from app.reviews import router as review_router
from app.coach_api import router as coach_router
from app import study_models
from app.study_api import router as study_router
from app.openings_api import router as openings_router
from app.bots_api import router as bots_router
from app.training_api import router as training_router
from app.learning_api import router as learning_router
from app.patterns_api import router as patterns_router
from app.study_courses_api import router as course_study_router
from app import puzzle_models, notation_models
from app.notation_api import router as notation_router

@asynccontextmanager
async def lifespan(app):
    yield
    close_short_engine()
    from app.review_classifiers import close as close_review_classifiers
    close_review_classifiers()
    from ml.notation.engine import close as close_notation_engine
    close_notation_engine()
    from ml.human.maia import close
    close()
    from ml.endgames.syzygy import close as close_syzygy
    close_syzygy()
    from ml.endgames.engine import close as close_endgame_engine
    close_endgame_engine()


app = FastAPI(title="Gambit", lifespan=lifespan)
app.add_middleware(AuthGate)
app.include_router(auth_router)
app.include_router(chess_router)
app.include_router(library_router)
app.include_router(review_router)
app.include_router(coach_router)
app.include_router(study_router)
app.include_router(openings_router)
app.include_router(bots_router)
app.include_router(training_router)
app.include_router(learning_router)
app.include_router(patterns_router)
app.include_router(course_study_router)
app.include_router(notation_router)


@app.get("/api/health")
def health():
    database = "unavailable"
    try:
        engine = create_engine(os.environ["DATABASE_URL"], connect_args={"connect_timeout": 3})
        try:
            with engine.connect() as connection:
                connection.execute(text("SELECT 1"))
                database = "ok"
        finally:
            engine.dispose()
    except Exception:
        pass
    try:
        result = subprocess.run(
            [os.environ.get("STOCKFISH_PATH", "/usr/games/stockfish")],
            input="uci\nquit\n", capture_output=True, text=True, timeout=5, check=True,
        )
        stockfish = "ok" if "uciok" in result.stdout else "unavailable"
    except (OSError, subprocess.SubprocessError):
        stockfish = "unavailable"
    return {"app": "gambit", "database": database, "stockfish": stockfish}
