import chess
import chess.engine
from app.classification import classify, score_data


def test_classification_uses_mover_perspective():
    board = chess.Board()
    before = score_data(chess.engine.PovScore(chess.engine.Cp(350), chess.WHITE))
    after = score_data(chess.engine.PovScore(chess.engine.Cp(0), chess.WHITE))
    lines = [{**before, "uci": ["e2e4"]}]
    assert classify(board, chess.Move.from_uci("a2a3"), before, after, lines)[0] == "Miss"
    assert classify(board, chess.Move.from_uci("e2e4"), before, after, lines)[0] == "Book"


def test_saved_reviews_are_versioned(client):
    pgn = '[White "White"]\n[Black "Black"]\n[Result "*"]\n\n1. e4 e5 2. Nf3 Nc6 *'
    game = client.post("/api/library/games/import-pgn", json={"pgn": pgn, "colour": "white"}).json()
    url = "/api/reviews/games/" + str(game["id"])
    first = client.post(url, json={"mode": "quick"})
    assert first.status_code == 202
    run = client.get("/api/reviews/" + str(first.json()["id"])).json()
    assert run["status"] == "complete", run["error"]
    assert len(run["moves"]) == 4
    assert run["moves"][0]["label"] == "Book"
    assert run["moves"][0]["fen_after"] == run["moves"][1]["fen_before"]
    second = client.post(url, json={"mode": "quick"}).json()
    assert second["version"] == 2
    assert len(client.get(url).json()) == 2
    assert client.get("/api/reviews/" + str(first.json()["id"])).json()["moves"] == run["moves"]


def test_board_analysis_is_temporary(client):
    response = client.post("/api/chess/position", json={"fen": chess.STARTING_FEN})
    assert response.status_code == 200
    assert client.get("/api/library/games").json()["total"] == 0
