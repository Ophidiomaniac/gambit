from sqlalchemy import select

from app.database import get_db
from app.main import app
from app.models import AnalyzedMove, Activity
from app.study_models import RatingEvent
from tests.test_coaching import seed


def test_interactive_training_records_once_without_rating_changes(client):
    run = seed(client)
    gen = app.dependency_overrides[get_db]()
    db = next(gen)
    try:
        move = db.get(AnalyzedMove, (run, 1))
        move.lines = [{"uci": ["d2d4"], "san": ["d4"], "cp": 20, "mate": None}]
        db.commit()
    finally:
        gen.close()
    items = client.get("/api/coach/training").json()
    assert len(items) == 1
    assert items[0]["analysis_id"] == run and "options" not in items[0]
    url = f"/api/coach/training/{run}/1"
    body = {"uci": "d2d4", "attempt": "a" * 32}
    result = client.post(url, json=body).json()
    assert result["correct"] and result["best"] == "d4"
    assert client.post(url, json=body).status_code == 200
    assert client.post(url, json={**body, "uci": "a2a5"}).status_code == 422
    gen = app.dependency_overrides[get_db]()
    db = next(gen)
    try:
        assert len(list(db.scalars(select(Activity).where(Activity.kind == "coach_practice")))) == 1
        assert not list(db.scalars(select(RatingEvent)))
    finally:
        gen.close()
    report = client.get("/api/coach/progress").json()
    assert report["practice"] == {"attempts": 1, "correct": 1}
    assert report["ratings"]["gambit"]


def test_good_move_keeps_review_coaching_but_is_not_a_game_puzzle(client):
    run = seed(client)
    gen = app.dependency_overrides[get_db]()
    db = next(gen)
    try:
        move = db.get(AnalyzedMove, (run, 1))
        move.label = "Good"
        move.lines = [{"uci": ["d2d4"], "san": ["d4"], "cp": 20, "mate": None}]
        db.add(Activity(event_key=f"game-puzzle-solved:{run}:1", kind="game_puzzle_solved",
                        details={"analysis_id": run, "ply": 1}, count=1))
        db.commit()
    finally:
        gen.close()
    assert client.get("/api/coach/training").json() == []
    assert client.post(f"/api/coach/training/{run}/1", json={"uci": "d2d4", "attempt": "a"*32}).status_code == 404
    progress = client.get("/api/coach/progress").json()["training_progress"]["game_puzzles"]
    assert progress == {"total": 0, "solved": 0, "remaining": 0}
    review = client.get(f"/api/reviews/{run}").json()
    assert review["moves"][0]["label"] == "Good"
    assert review["moves"][0]["lines"][0]["uci"] == ["d2d4"]
    assert review["coaching"]["1"]["steps"][1]["line_id"]
