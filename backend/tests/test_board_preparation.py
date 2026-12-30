from test_coaching import seed
from app import board_observations


def test_saved_board_insights_are_prepared_explicitly_and_only_read_on_open(client, monkeypatch):
    run = seed(client)
    calls = []
    def prepare(move, colour, rating=None, cancellation=None):
        calls.append(move.ply)
        return {"steps": [{"type": "move", "text": "Prepared", "frames": [], "parts": []}],
                "use_llm": False, "human_available": False}
    monkeypatch.setattr(board_observations, "prepare", prepare)
    before = client.get(f"/api/reviews/{run}/insights/1?board_only=true").json()
    assert before["preparing"] and not calls
    response = client.post(f"/api/reviews/{run}/board/prepare", json={})
    assert response.status_code == 202
    assert sorted(calls) == [1, 2]
    calls.clear()
    cached = client.get(f"/api/reviews/{run}/insights/1?board_only=true").json()
    assert cached["steps"][0]["text"] == "Prepared"
    detail = client.get(f"/api/reviews/{run}").json()
    assert detail["board_observations"]["1"]["steps"][0]["text"] == "Prepared"
    assert not calls
