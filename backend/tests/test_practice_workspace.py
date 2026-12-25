from app.database import get_db
from app.main import app
from app.models import Game, GameAnalysis
from ml.coaching import exploration
from tests.test_coaching import seed


def test_recent_game_card_includes_owner_ratings_and_result(client):
    run = seed(client)
    session = app.dependency_overrides[get_db]()
    db = next(session)
    try:
        game = db.get(Game, db.get(GameAnalysis, run).game_id)
        game.white_rating, game.black_rating = 1450, 1520
        game.owner_outcome = "loss"
        db.commit()
    finally:
        session.close()
    recent = client.get("/api/coach/progress").json()["recent_games"][0]
    assert recent["colour"] == "white"
    assert recent["your_rating"] == 1450
    assert recent["opponent_rating"] == 1520
    assert recent["outcome"] == "loss"
    assert "labels" not in recent


def test_practice_explanation_returns_only_comment(client, monkeypatch):
    import chess
    monkeypatch.setattr(exploration, "comment", lambda fen, uci: {"body": "The pawn controls the centre.", "model": "test"})
    response = client.post("/api/coach/practice/explain", json={"fen": chess.STARTING_FEN, "uci": "e2e4"})
    assert response.status_code == 200
    assert response.json()["body"] == "The pawn controls the centre."
    assert "lines" not in response.json()
    assert client.post("/api/coach/practice/explain", json={"fen": chess.STARTING_FEN, "uci": "bad"}).status_code == 422


def test_unrated_game_uses_labelled_gambit_estimate(client):
    seed(client)
    recent = client.get("/api/coach/progress").json()["recent_games"][0]
    assert recent["rating_estimated"] is True
    assert recent["your_rating"] > 0
    assert recent["opponent_rating"] == 0
