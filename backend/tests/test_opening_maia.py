import chess
from ml.openings import human


def test_opening_predictions_are_cached_and_legal(client, monkeypatch):
    human.predictions.cache_clear()
    def predict(fen, own, opp, count=3):
        board = chess.Board(fen)
        return {"moves": [{"uci": m.uci(), "san": board.san(m)} for m in list(board.legal_moves)[:count]]}
    monkeypatch.setattr(human.maia, "predict", predict)
    response = client.get("/api/openings/italian/maia")
    assert response.status_code == 200
    data = response.json()["lines"][0]
    assert len(data["lines"]) == 3
    for line in data["lines"]:
        board = chess.Board(data["fen"])
        for move in line["uci"]:
            board.push_uci(move)
    monkeypatch.setattr(human.maia, "predict", lambda *a, **kw: (_ for _ in ()).throw(AssertionError()))
    assert client.get("/api/openings/italian/maia").status_code == 200
    human.predictions.cache_clear()
