import chess

from app.database import get_db
from app.main import app
from app.models import AnalyzedMove, Game, GameAnalysis, utcnow
from ml.coaching import evidence, llm


def seed(client):
    game = client.post("/api/library/games/import-pgn", json={
        "pgn": '[White "White"]\n[Black "Black"]\n[Result "*"]\n\n1. e4 e5 *',
        "colour": "white",
    }).json()
    generator = app.dependency_overrides[get_db]()
    db = next(generator)
    try:
        run = GameAnalysis(game_id=game["id"], version=1, status="complete", mode="quick", settings={})
        db.add(run)
        db.flush()
        board = chess.Board()
        score = {"cp": 0, "mate": None, "numeric": 0, "white_probability": .5}
        for ply, uci in enumerate(("e2e4", "e7e5"), 1):
            move = chess.Move.from_uci(uci)
            before, san = board.fen(), board.san(move)
            colour = "white" if board.turn else "black"
            board.push(move)
            db.add(AnalyzedMove(analysis_id=run.id, ply=ply, fen_before=before, fen_after=board.fen(),
                san=san, uci=uci, colour=colour, move_number=1, before_score=score, after_score=score,
                lines=[{"uci": [uci], "cp": 0, "mate": None}], label="Mistake", cp_loss=150, forced=False))
        db.commit()
        return run.id
    finally:
        generator.close()


def test_chat_persists_and_lesson_can_be_reviewed(client, monkeypatch):
    run = seed(client)
    monkeypatch.setattr(llm, "complete", lambda messages: ("Consider the engine line.", "test-model"))
    url = f"/api/coach/reviews/{run}/moves/1"
    assert client.get(url).json()["messages"] == []
    response = client.post(url + "/messages", json={"question": "Why?"})
    assert response.status_code == 200
    assert [m["role"] for m in response.json()["messages"]] == ["user", "assistant"]
    assert client.get(url).json()["messages"][1]["content"] == "Consider the engine line."
    assert client.post(url + "/lesson").status_code == 200
    assert client.post(url + "/lesson").status_code == 200
    lessons = client.get("/api/coach/lessons").json()
    assert len(lessons) == 1 and lessons[0]["ply"] == 1
    assert client.post(f'/api/coach/lessons/{lessons[0]["id"]}/review').json()["repetitions"] == 1
    # Only the owner's white move contributes, not Black's.
    assert client.get("/api/coach/weaknesses").json()["move_accuracy"] == 1


def test_unavailable_model_does_not_persist_partial_chat(client, monkeypatch):
    run = seed(client)
    def fail(_):
        raise llm.CoachUnavailable("Unavailable")
    monkeypatch.setattr(llm, "complete", fail)
    url = f"/api/coach/reviews/{run}/moves/1"
    assert client.post(url + "/messages", json={"question": "Why?"}).status_code == 503
    assert client.get(url).json()["messages"] == []
    assert client.post(url + "/lesson").status_code == 409
    assert client.get(f"/api/coach/reviews/{run}/moves/99").status_code == 404


def test_variations_stop_at_illegal_moves():
    result = evidence.variation(chess.STARTING_FEN, ["e2e4", "e2e3", "e7e5"])
    assert result == {"san": ["e4"], "uci": ["e2e4"]}
