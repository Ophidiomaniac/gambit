import chess
from ml.patterns.catalog import PATTERNS, BY_ID, PINNED_IDS
from ml.patterns import engine, lessons


def test_catalog_and_piece_steps():
    assert len(PATTERNS) >= 50
    assert len(BY_ID) == len(PATTERNS)
    assert {p.phase for p in PATTERNS} == {"Opening", "Middlegame", "Endgame"}
    from ml.patterns.routes import ORIGINS
    assert {p.id for p in PATTERNS if "/" in p.setup} == set(ORIGINS)
    for pattern in PATTERNS:
        assert 1 <= pattern.level <= 5
        sections = lessons.sections(pattern)
        assert len(sections) == (16 if pattern.id in PINNED_IDS else 10)
        if pattern.id in PINNED_IDS:
            assert all(section["steps"] for section in sections)
            for section in sections:
                for step in section["steps"]:
                    assert step["body"]
                    assert chess.Board(step["fen"]).is_valid()
            continue
        assert sections[0]["title"].startswith("White")
        black_start = next(i for i, section in enumerate(sections) if section["title"].startswith("Black"))
        for side, index in ((chess.WHITE, 1), (chess.BLACK, black_start + 1)):
            board = engine.board_for(pattern, side)
            assert board.is_valid() and not board.is_game_over(), pattern.id
            steps = sections[index]["steps"]
            assert len(steps) == len(board.piece_map()), pattern.id
            assert {s["highlight"] for s in steps} == {chess.square_name(s) for s in board.piece_map()}
            assert all(s["body"] for s in steps)


def test_pattern_api_and_progress(client, monkeypatch):
    from app import patterns_api
    pattern = next(p for p in PATTERNS if p.id not in PINNED_IDS)
    data = {}
    for side, key in ((chess.WHITE, "white"), (chess.BLACK, "black")):
        board = engine.board_for(pattern, side)
        move = next(iter(board.legal_moves))
        data[key] = {"options": [{"moves": [move.uci()], "score": 0}], "risk": None}
    monkeypatch.setattr(patterns_api.engine, "stored", lambda db, p: data)
    listing = client.get("/api/patterns")
    assert listing.status_code == 200
    assert len(listing.json()) == len(PATTERNS)
    detail = client.get("/api/patterns/" + pattern.id).json()
    assert detail["analysis_status"] == "ready"
    assert detail["sections"][3]["steps"][0]["line"][1]["uci"]
    for stage in range(10):
        r = client.post("/api/patterns/" + pattern.id + "/progress", json={"stage": stage})
        assert r.status_code == 200
    assert r.json()["completed"] == list(range(10))
    again = client.post("/api/patterns/" + pattern.id + "/progress", json={"stage": 9})
    assert again.json()["completed"] == list(range(10))
    assert client.get("/api/patterns/no-such-pattern").status_code == 404
    assert client.post("/api/patterns/" + pattern.id + "/progress", json={"stage": 10}).status_code == 422
