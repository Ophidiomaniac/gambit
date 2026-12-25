from app.main import app



def test_pgn_replay(client):
    r = client.post("/api/chess/load", json={"pgn": "1. e4 e5 2. Nf3 Nc6 *"})
    assert r.status_code == 200
    positions = r.json()["positions"]
    assert len(positions) == 5
    assert positions[-1]["san"] == "Nc6"


def test_illegal_move_and_fen(client):
    fen = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
    r = client.post("/api/chess/position", json={"fen": fen})
    assert len(r.json()["legal"]) == 20
    assert client.post("/api/chess/line", json={"fen": fen, "moves": ["e2e5"]}).status_code == 422
    assert client.post("/api/chess/load", json={"fen": "invalid"}).status_code == 422


def test_engine_pv_is_legal(client):
    from app import chess_api

    fen = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
    with chess_api.stream_engine_slot:
        r = client.post("/api/chess/analyse", json={"fen": fen, "seconds": 0.2})
    assert r.status_code == 200
    warm_engine = chess_api.short_engine
    assert warm_engine is not None
    assert client.post("/api/chess/analyse", json={"fen": fen, "seconds": 0.2}).status_code == 200
    assert chess_api.short_engine is warm_engine
    for line in r.json()["lines"]:
        assert line["uci"]
        assert client.post("/api/chess/line", json={"fen": fen, "moves": line["uci"]}).status_code == 200


def test_progressive_analysis(client):
    import json
    fen = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
    r = client.post("/api/chess/analyse-stream", json={"fen": fen, "max_depth": 10})
    assert r.status_code == 200
    events = [json.loads(line) for line in r.text.splitlines()]
    updates = [e for e in events if e["type"] == "update"]
    assert updates and updates[-1]["depth"] == 10
    assert len(updates[-1]["lines"]) == 3
    assert events[-1]["type"] == "done"
