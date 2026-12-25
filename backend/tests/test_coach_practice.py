from sqlalchemy import select

from app.database import get_db
from app.main import app
from app.models import AnalyzedMove, Activity
from app.study_models import RatingEvent
from tests.test_coaching import seed


def test_interactive_training_records_once_and_updates_ratings(client):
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
        assert len(list(db.scalars(select(RatingEvent)))) == 2
    finally:
        gen.close()
    report = client.get("/api/coach/progress").json()
    assert report["practice"] == {"attempts": 1, "correct": 1}
    assert report["ratings"]["gambit"]
