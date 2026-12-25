import chess
from sqlalchemy import select, func

from app.database import get_db
from app.main import app
from app.study_models import RatingEvent
from ml.bots import service


def test_bot_game_resume_resign_and_profile(client, monkeypatch):
    monkeypatch.setattr(service.maia, "status", lambda: {"available": True})
    monkeypatch.setattr(service, "opponent_move", lambda board, engine, elo: chess.Move.from_uci("e7e5"))
    started = client.post("/api/bots", json={"colour": "white", "engine": "maia", "rating": 1500})
    assert started.status_code == 200
    game = started.json()
    assert game["outcome"] == "playing"
    assert client.get("/api/bots/active").json()[0]["id"] == game["id"]
    assert client.get("/api/library/games").json()["total"] == 0
    assert client.post("/api/bots", json={"colour": "white"}).status_code == 409
    moved = client.post(f"/api/bots/{game['id']}/move", json={"uci": "e2e4", "ply": 0})
    assert moved.status_code == 200
    assert [p["uci"] for p in moved.json()["positions"]] == [None, "e2e4", "e7e5"]
    assert client.post(f"/api/bots/{game['id']}/move", json={"uci": "d2d4", "ply": 0}).status_code == 409
    ended = client.post(f"/api/bots/{game['id']}/resign")
    assert ended.json()["outcome"] == "loss"
    assert client.post(f"/api/bots/{game['id']}/resign").status_code == 200
    assert client.get("/api/bots/active").json() == []
    assert client.get("/api/library/games").json()["games"][0]["source"] == "bot"
    report = client.get("/api/coach/progress").json()
    assert report["game_results"][0]["source"] == "bot"
    assert report["game_results"][0]["outcome"] == "loss"
    assert report["ratings"]["gambit"]
    gen = app.dependency_overrides[get_db]()
    db = next(gen)
    try:
        assert db.scalar(select(func.count()).select_from(RatingEvent)) == 1
    finally:
        gen.close()


def test_bot_checkmate_finishes_and_rejects_illegal_move(client, monkeypatch):
    monkeypatch.setattr(service.maia, "status", lambda: {"available": True})
    replies = iter(["e7e5", "d8h4"])
    monkeypatch.setattr(service, "opponent_move", lambda *args: chess.Move.from_uci(next(replies)))
    game = client.post("/api/bots", json={"colour": "white"}).json()
    url = f"/api/bots/{game['id']}/move"
    assert client.post(url, json={"uci": "e2e5", "ply": 0}).status_code == 422
    assert client.post(url, json={"uci": "f2f3", "ply": 0}).status_code == 200
    result = client.post(url, json={"uci": "g2g4", "ply": 2}).json()
    assert result["outcome"] == "loss"
    assert result["positions"][-1]["san"] == "Qh4#"


def test_black_starts_with_bot_move(client, monkeypatch):
    monkeypatch.setattr(service.maia, "status", lambda: {"available": True})
    monkeypatch.setattr(service, "opponent_move", lambda *args: chess.Move.from_uci("e2e4"))
    game = client.post("/api/bots", json={"colour": "black", "engine": "maia", "rating": 1400}).json()
    assert game["colour"] == "black"
    assert game["positions"][-1]["uci"] == "e2e4"
