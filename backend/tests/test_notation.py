import chess
import pytest

from ml.notation.exercises import bank, choose, score, time_limit, move_kind


def test_generated_exercises_are_unambiguous_and_legal():
    pools = bank()
    assert set(pools) == {"square", "move", "capture", "check", "mate", "disambiguation",
                          "castle", "promotion", "en_passant"}
    for kind, exercises in pools.items():
        for ex in exercises:
            board = chess.Board(ex["fen"])
            assert board.is_valid()
            if kind == "square":
                assert ex["answer"] == ex["prompt"]
                continue
            move = board.parse_san(ex["prompt"])
            assert move.uci() == ex["answer"]
            assert move_kind(board, move, ex["prompt"]) == kind


def test_scoring_and_limits():
    assert time_limit(599) is None
    assert time_limit(600) == 10
    assert time_limit(1200) == 10
    assert time_limit(3000) == 4
    assert score(0, 0, 0, None, True, 0) > score(0, 0, 18000, None, True, 0) >= 0
    assert score(0, 0, 30000, None, True, 0) == 0
    assert score(0, 0, 1000, None, False, 0) < 0
    assert score(700, 0, 15000, 10, False, 0) < score(700, 0, 15000, 10, True, 0) < 0
    assert score(700, 0, 1000, 10, True, 4) < score(700, 0, 1000, 10, True, 0) < 10


def test_single_attempt_and_independent_rating(client):
    stats = client.get("/api/notation/stats").json()
    assert stats["rating"] == 0
    first = client.post("/api/notation/next").json()
    assert first["status"] == "active" and first["answer"] is None
    assert client.post("/api/notation/next").json()["id"] == first["id"]
    result = client.post(f"/api/notation/{first['id']}/answer", json={"give_up": True})
    assert result.status_code == 200
    assert result.json()["rating_change"] == -6
    assert client.post(f"/api/notation/{first['id']}/answer", json={"give_up": True}).status_code == 409
    assert client.get("/api/notation/stats").json()["rating"] == -6
    assert client.get("/api/training/puzzles").json()["rating"] == 1200
    assert client.get("/api/coach/progress").json()["ratings"]["notation"][-1]["rating"] == -6
