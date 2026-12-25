from sqlalchemy import select

from app.database import get_db
from app.main import app
from app.models import AnalyzedMove, Activity
from tests.test_coaching import seed


def test_practice_uses_only_owner_positions_and_records_once(client):
    run = seed(client)
    generator = app.dependency_overrides[get_db]()
    db = next(generator)
    try:
        move = db.get(AnalyzedMove, (run, 1))
        move.lines = [{"uci": ["d2d4"], "san": ["d4"], "cp": 20, "mate": None}]
        db.commit()
    finally:
        generator.close()
    items = client.get("/api/coach/practice/move_accuracy").json()
    assert len(items) == 1
    assert {o["uci"] for o in items[0]["options"]} == {"d2d4", "e2e4"}
    url = f"/api/coach/practice/move_accuracy/{run}/1"
    body = {"choice": "d2d4", "attempt": "a" * 32}
    response = client.post(url, json=body)
    assert response.json() == {"correct": True, "best": "d4", "line": ["d4"]}
    assert client.post(url, json=body).status_code == 200
    assert client.post(url, json={**body, "choice": "a2a3"}).status_code == 422
    generator = app.dependency_overrides[get_db]()
    db = next(generator)
    try:
        assert len(list(db.scalars(select(Activity).where(Activity.kind == "coach_practice")))) == 1
    finally:
        generator.close()
