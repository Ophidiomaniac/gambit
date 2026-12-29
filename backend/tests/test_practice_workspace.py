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
    def stream_comment(data, learner_colour):
        assert learner_colour == "black"
        return iter(("The pawn controls the centre.",))

    monkeypatch.setattr(exploration, "stream_comment", stream_comment)
    response = client.post("/api/coach/practice/explain", json={
        "fen": chess.STARTING_FEN, "uci": "e2e4", "learner_colour": "black"})
    assert response.status_code == 200
    assert [__import__("json").loads(line) for line in response.text.splitlines()] == [{"type": "text", "text": "The pawn controls the centre."}, {"type": "done"}]
    assert client.post("/api/coach/practice/explain", json={"fen": chess.STARTING_FEN, "uci": "bad"}).status_code == 422


def test_unrated_game_uses_labelled_gambit_estimate(client):
    seed(client)
    recent = client.get("/api/coach/progress").json()["recent_games"][0]
    assert recent["rating_estimated"] is True
    assert recent["your_rating"] > 0
    assert recent["opponent_rating"] == 0


def test_game_puzzle_completion_counts_unique_positions_after_retry(client, monkeypatch):
    from app.models import AnalyzedMove
    from ml.coaching import training
    run = seed(client)
    session = app.dependency_overrides[get_db]()
    db = next(session)
    try:
        move = db.get(AnalyzedMove, (run, 1))
        move.lines = [{"uci": ["d2d4"], "san": ["d4"], "cp": 20, "mate": None}]
        db.commit()
    finally:
        session.close()
    monkeypatch.setattr(training, "examine_choice", lambda *args: (None, []))
    items = client.get("/api/coach/training").json()
    assert len(items) == 1
    params = {"tag": items[0]["tags"][0]}
    assert client.get("/api/coach/training", params=params).json() == items
    url = f"/api/coach/training/{run}/1"
    attempt = "a" * 32
    wrong = client.post(url, json={"uci": "e2e4", "attempt": attempt}).json()
    assert not wrong["correct"]
    assert wrong["explanation"] == ""
    assert "best" not in wrong and "line" not in wrong and "punishment" not in wrong
    assert client.get("/api/coach/training").json() == items
    assert client.post(url, json={"uci": "d2d4", "attempt": attempt}).json()["correct"]
    assert not client.get("/api/coach/training").json()
    assert not client.get("/api/coach/training", params=params).json()
    assert client.post(url, json={"uci": "d2d4", "attempt": "b" * 32}).json()["correct"]
    progress = client.get("/api/coach/progress").json()["training_progress"]["game_puzzles"]
    assert progress == {"total": 1, "solved": 1, "remaining": 0}


def test_accepted_practice_move_describes_its_own_piece():
    import chess
    from ml.coaching.move_facts import describe_move
    from ml.coaching.training import choice_explanation
    board = chess.Board("4k3/8/8/8/8/8/5P2/2B1K3 w - - 0 1")
    pawn = describe_move(board, chess.Move.from_uci("f2f4"))
    bishop = describe_move(board, chess.Move.from_uci("c1g5"))
    text = choice_explanation(pawn, bishop, True, [])
    assert "f4 moves the pawn from f2 to f4" in text
    assert "bishop" not in text
    wrong = choice_explanation(pawn, bishop, False, [])
    assert "Bg5 moves the bishop from c1 to g5" in wrong
