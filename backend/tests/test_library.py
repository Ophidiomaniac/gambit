from datetime import datetime, timezone
import httpx
from app import library


def test_import_deduplicates_and_filters(client, monkeypatch):
    now = datetime.now(timezone.utc)
    month = now.strftime("%Y/%m")
    base = "https://api.chess.com/pub/player/example/games/"
    raw = {
        "url": "https://www.chess.com/game/live/12345",
        "pgn": '[Event "Live Chess"]\n[White "example"]\n[Black "opponent"]\n\n1. e4 e5 1-0',
        "end_time": int(now.timestamp()), "time_class": "rapid", "rules": "chess",
        "time_control": "600", "rated": True,
        "white": {"username": "example", "rating": 800, "result": "win"},
        "black": {"username": "opponent", "rating": 810, "result": "resigned"},
    }
    def respond(request):
        if request.url.path.endswith("/archives"):
            return httpx.Response(200, json={"archives": [base + month]})
        return httpx.Response(200, json={"games": [raw, {**raw, "time_class": "blitz"}]})
    monkeypatch.setattr(library, "chess_client", lambda: httpx.Client(transport=httpx.MockTransport(respond)))
    job = client.post("/api/library/imports", json={"username": "Example"}).json()
    assert client.get("/api/library/imports/" + str(job["id"])).json()["imported"] == 1
    job = client.post("/api/library/imports", json={"username": "example"}).json()
    assert client.get("/api/library/imports/" + str(job["id"])).json()["imported"] == 0
    games = client.get("/api/library/games", params={"outcome": "win"}).json()
    assert games["total"] == 1
    assert client.get("/api/library/games/" + str(games["games"][0]["id"])).json()["pgn"] == raw["pgn"]
    assert client.get("/api/library/activity").json()["days"] == {}


def test_activity_is_idempotent(client):
    event = {"session_id": "12345678-1234-1234-1234-123456789abc", "kind": "analysis"}
    assert client.post("/api/library/activity", json=event).status_code == 200
    assert client.post("/api/library/activity", json=event).status_code == 200
    days = client.get("/api/library/activity").json()["days"]
    assert sum(d.get("analysis", 0) for d in days.values()) == 1


def test_activity_excludes_imports_and_internal_caches(client):
    from app.database import get_db
    from app.main import app
    from app.models import Activity
    dependency = app.dependency_overrides[get_db]()
    db = next(dependency)
    try:
        for kind in ("import", "pattern_engine_cache", "pattern_progress", "general_puzzle_failed", "notation_puzzle_solved", "game_review", "pattern_completed"):
            db.add(Activity(event_key="test:" + kind, kind=kind, count=2))
        db.commit()
    finally:
        dependency.close()
    days = client.get("/api/library/activity").json()["days"]
    totals = {}
    for day in days.values():
        for kind, count in day.items():
            totals[kind] = totals.get(kind, 0) + count
    assert totals == {"notation_puzzle_solved": 2, "game_review": 2, "pattern_completed": 2}
