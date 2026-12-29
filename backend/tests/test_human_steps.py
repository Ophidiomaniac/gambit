from tests.test_coaching import seed
from ml.coaching import human_steps


def test_maia_steps_are_returned_and_cached(client, monkeypatch):
    import chess
    run = seed(client)
    monkeypatch.setattr(human_steps.maia, "status", lambda: {"available": True})
    def predict(fen, own, opponent, count=3):
        board = chess.Board(fen)
        return {"moves": [{"uci": m.uci(), "san": board.san(m)}
                          for m in list(board.legal_moves)[:count]]}
    monkeypatch.setattr(human_steps.maia, "predict", predict)
    monkeypatch.setattr(human_steps.llm, "complete", lambda *a, **k: ('{}', "test"))
    client.get(f"/api/reviews/{run}").raise_for_status()
    response = client.post(f"/api/reviews/{run}/human-steps/1", json={})
    assert response.status_code == 200, response.text
    data = response.json()
    assert len(data["steps"]) == 6
    assert len(data["branches"]) == 4
    assert data["steps"][2]["title"].startswith("This is what pros would do")
    assert data["steps"][5]["title"].startswith("This sequence would also work for your ELO")
    monkeypatch.setattr(human_steps.maia, "predict", lambda *a, **k: (_ for _ in ()).throw(AssertionError()))
    assert client.post(f"/api/reviews/{run}/human-steps/1", json={}).status_code == 200


def test_human_step_streams_and_saves(client, monkeypatch):
    import chess, json
    run = seed(client)
    monkeypatch.setattr(human_steps.maia, "status", lambda: {"available": True})
    def predict(fen, own, opponent, count=3):
        board = chess.Board(fen)
        return {"moves": [{"uci": m.uci(), "san": board.san(m)}
                          for m in list(board.legal_moves)[:count]]}
    monkeypatch.setattr(human_steps.maia, "predict", predict)
    client.get(f"/api/reviews/{run}").raise_for_status()
    client.post(f"/api/reviews/{run}/human-steps/1", json={}).raise_for_status()
    monkeypatch.setattr(human_steps.coach_chain, "stream", lambda *args: iter(["The move ", "develops a piece."]))
    response = client.post(f"/api/reviews/{run}/human-steps/1/explain/2", json={})
    response.raise_for_status()
    events = [json.loads(line) for line in response.text.splitlines()]
    assert events[-1]["type"] == "done"
    assert "".join(e.get("text", "") for e in events) == "The move develops a piece."
    monkeypatch.setattr(human_steps.coach_chain, "stream", lambda *args: (_ for _ in ()).throw(AssertionError("Unexpected regeneration")))
    cached = client.post(f"/api/reviews/{run}/human-steps/1/explain/2", json={})
    cached.raise_for_status()
    assert "".join(json.loads(line).get("text", "") for line in cached.text.splitlines()) == "The move develops a piece."
