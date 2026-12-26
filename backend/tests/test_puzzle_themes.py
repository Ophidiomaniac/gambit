import chess
from sqlalchemy import select

from app.database import get_db
from app.main import app
from app.puzzle_models import Puzzle, PuzzleAttempt
from ml.puzzles.themes import primary_theme, puzzle_themes


def test_one_core_theme_prefers_specific_mate_and_is_stable():
    fen = "6k1/5ppp/8/8/8/8/5PPP/4R1K1 w - - 0 1"
    assert puzzle_themes(fen, ["e1e8"], ["Mate", "Mate in one", "Checkmate", "Endgame"]) == ["Mate in 1"]
    assert primary_theme(fen, ["e1e8"], ["Mate in 1"]) == "Mate in 1"


def test_theme_practice_and_retry_accuracy(client):
    db = next(app.dependency_overrides[get_db]())
    for theme in ("Fork", "Pin"):
        db.add(Puzzle(fingerprint=theme, fen="rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2",
                      solution=["g1f3", "b8c6", "f1b5"],
                      themes=[theme], rating=1200))
    db.commit()
    fork = client.post("/api/training/puzzles/next", json={"theme": "Fork"}).json()
    pin = client.post("/api/training/puzzles/next", json={"theme": "Pin"}).json()
    assert fork["id"] != pin["id"]
    assert client.post("/api/training/puzzles/next", json={"theme": "Fork"}).json()["id"] == fork["id"]
    endpoint = f"/api/training/puzzles/{fork['id']}"
    client.post(endpoint, json={"move": "f2f3"}).raise_for_status()
    client.post(endpoint, json={"retry": True}).raise_for_status()
    client.post(endpoint, json={"move": "g1f3"}).raise_for_status()
    result = client.post(endpoint, json={"move": "f1b5"}).json()
    assert result["status"] == "solved" and result["accurate"] is False
    stats = client.get("/api/training/puzzles").json()
    assert stats["themes"] == {"Fork": {"attempts": 1, "solved": 1, "correct": 0}}
    assert stats["solved"] == 1 and stats["correct"] == 0
    assert client.post("/api/training/puzzles/next", json={"theme": "Unknown"}).status_code == 422
    assert len(list(db.scalars(select(PuzzleAttempt)))) == 2
