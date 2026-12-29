import chess
from types import SimpleNamespace
from ml.coaching import board_insights as insights, review_chat


def play(sans):
    b = chess.Board()
    for san in sans.split():
        b.push_san(san)
    return b


def test_fork_and_defense_are_board_derived():
    b = play("e4 e5 Nf3 Nc6")
    move = b.parse_san("Nxe5")
    steps = insights.move_insights(b, move, [move.uci()])
    fork = next(x for x in steps if x["kind"] == "fork")
    assert {"e5", "c6", "d7", "f7"} <= set(fork["squares"])
    assert {a["to"] for a in fork["arrows"]} == {"c6", "d7", "f7"}
    assert all(a["kind"] == "attack" for a in fork["arrows"])
    b = play("e4 e5 Nf3")
    move = b.parse_san("Nc6")
    defense = next(x for x in insights.move_insights(b, move, []) if x["kind"] == "defend")
    assert {"from": "c6", "to": "e5", "kind": "defend"} in defense["arrows"]


def test_discovered_attack_and_legal_exchange():
    b = chess.Board("4k3/4q3/8/8/8/8/4B3/4R1K1 w - - 0 1")
    move = b.parse_san("Bd3")
    steps = insights.move_insights(b, move, [move.uci()])
    discovered = next(x for x in steps if x["kind"] == "discovered")
    assert {"from": "e1", "to": "e7", "kind": "attack"} in discovered["arrows"]
    b.push(move)
    assert insights.exchange_score(b, chess.E1, chess.E7) > 0


def test_exchange_avoids_illegal_capture_and_even_trade():
    b = chess.Board("4k3/8/8/3p4/4P3/8/8/4K3 w - - 0 1")
    assert insights.exchange_score(b, chess.E4, chess.D5) == 100
    b = chess.Board("4k3/8/2p5/3p4/4P3/8/8/4K3 w - - 0 1")
    assert insights.exchange_score(b, chess.E4, chess.D5) == 0
    assert insights.exchange_score(b, chess.E4, chess.E8) is None


def test_mode_and_resolution():
    moves = [SimpleNamespace(ply=1, move_number=1, colour="white", san="e4"),
             SimpleNamespace(ply=2, move_number=1, colour="black", san="e5"),
             SimpleNamespace(ply=3, move_number=2, colour="white", san="Nf3")]
    assert review_chat.resolve(moves, 1, "Why 1...e5?") == 2
    assert review_chat.resolve(moves, 2, "Explain move 1 for black") == 2
    assert review_chat.resolve(moves, 3, "Why this move?") == 3
    b = play("e4 e5")
    m = b.parse_san("Nf3")
    row = SimpleNamespace(label="Blunder", fen_before=b.fen(), uci=m.uci(), lines=[{}], after_lines=[{}])
    assert not insights.use_language_model("board", row)
    assert insights.use_language_model("llm", row)


def test_default_review_uses_no_llm_and_chat_is_on_demand(client, monkeypatch):
    from ml.coaching import coach_chain, review_chat
    def forbidden(*args, **kwargs):
        raise AssertionError("Board review must not call the language model")
    monkeypatch.setattr(coach_chain, "infer", forbidden)
    monkeypatch.setattr(coach_chain, "present", forbidden)
    pgn = '[White "White"]\n[Black "Black"]\n[Result "*"]\n\n1. e4 e5 2. Nf3 Nc6 *'
    game = client.post("/api/library/games/import-pgn", json={"pgn": pgn, "colour": "white"}).json()
    start = client.post("/api/reviews/games/" + str(game["id"]), json={"mode": "quick"})
    assert start.status_code == 202
    run_id = start.json()["id"]
    result = client.get(f"/api/reviews/{run_id}").json()
    assert result["status"] == "complete"
    assert result["settings"]["coach_mode"] == "board"
    data = client.get(f"/api/reviews/{run_id}/insights/3")
    assert data.status_code == 200 and not data.json()["use_llm"]
    assert data.json()["played"][0]["insights"]
    explored = client.post(f"/api/reviews/{run_id}/explore/insights",
                           json={"root_ply": 2, "moves": ["g1f3"]})
    assert explored.status_code == 200 and not explored.json()["use_llm"]
    target = client.post(f"/api/reviews/{run_id}/chat/resolve", json={"selected_ply": 3, "question": "Why 2...Nc6?"})
    assert target.json()["ply"] == 4
    captured = {}
    def stream(data):
        captured.update(data)
        yield "Nc6 develops the knight."
    monkeypatch.setattr(review_chat, "stream", stream)
    response = client.post(f"/api/reviews/{run_id}/chat", json={
        "selected_ply": 4, "question": "Why 2...Nc6?", "history": []})
    assert response.status_code == 200 and '"type": "done"' in response.text
    assert captured["focus"]["ply"] == 4
    assert len(captured["game_score"]) == 4


def test_self_board_insights_validate_position(client):
    before = chess.Board()
    move = before.parse_san("e4")
    after = before.copy()
    after.push(move)
    response = client.post("/api/chess/board-insights", json={
        "fen": after.fen(), "previous": before.fen(), "played": move.uci()})
    assert response.status_code == 200
    assert response.json()["played"][0]["kind"] == "move"
    assert all(item["fen"] == after.fen() for item in response.json()["played"])
    invalid = client.post("/api/chess/board-insights", json={
        "fen": before.fen(), "previous": before.fen(), "played": move.uci()})
    assert invalid.status_code == 422
    assert client.post("/api/chess/board-insights", json={"fen": before.fen()}).json()["played"] == []
