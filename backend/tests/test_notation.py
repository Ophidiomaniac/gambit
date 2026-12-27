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
            if kind == "square":
                assert ex["answer"] == ex["prompt"]
                continue
            assert board.is_valid()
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


def test_sequence_and_one_chance(client, monkeypatch):
    from ml.notation import service
    from ml.notation.builder import pool_key
    from app.database import get_db
    from app.main import app
    ex = {"kind": "sequence", "fen": chess.STARTING_FEN, "prompt": "e4 e5 Nf3",
          "sans": ["e4", "e5", "Nf3"], "moves": ["e2e4", "e7e5", "g1f3"],
          "answer": "e2e4", "difficulty": 600, "explanation": "Play e4 and Nf3.",
          "engine_selected": True}
    monkeypatch.setattr(service, "select_exercise", lambda db, rating, rng: (ex, pool_key(ex), 0))
    first = client.post("/api/notation/next").json()
    reply = client.post(f"/api/notation/{first['id']}/answer", json={"response": "e2e4"}).json()
    assert reply["status"] == "active" and reply["ply"] == 2
    assert [u["san"] for u in reply["updates"]] == ["e4", "e5"]
    failed = client.post(f"/api/notation/{first['id']}/answer", json={"response": "d2d4"}).json()
    assert failed["status"] == "wrong" and failed["solves_after"] == 0
    assert client.post(f"/api/notation/{first['id']}/answer", json={"response": "g1f3"}).status_code == 409
    again = client.post("/api/notation/next").json()
    assert again["id"] != first["id"] and again["repeat_count"] == 0
    client.post(f"/api/notation/{again['id']}/answer", json={"response": "e2e4"})
    solved = client.post(f"/api/notation/{again['id']}/answer", json={"response": "g1f3"}).json()
    assert solved["status"] == "correct" and solved["solves_after"] == 1


def test_retire_after_four_successes(client, monkeypatch):
    import random
    from app.database import get_db
    from app.main import app
    from app.notation_models import NotationAttempt
    from ml.notation import service
    from ml.notation.builder import pool_key
    gen = app.dependency_overrides[get_db]()
    db = next(gen)
    try:
        ex = {"kind": "square", "fen": chess.STARTING_FEN, "prompt": "e4", "answer": "e4",
              "difficulty": 0, "explanation": "File e, rank 4."}
        other = {**ex, "prompt": "d4", "answer": "d4"}
        for _ in range(service.MAX_SOLVES):
            db.add(NotationAttempt(fingerprint=pool_key(ex), pool_key=pool_key(ex), exercise=ex,
                status="correct", rating_before=0, rating_after=1, repeat_count=0, ply=0))
        db.commit()
        candidates = iter([ex, other])
        monkeypatch.setattr(service, "build", lambda rating, rng: next(candidates))
        chosen, key, count = service.select_exercise(db, 0, random.Random(1))
        assert key == pool_key(other) and count == 0
    finally:
        gen.close()


def test_builder_uses_engine_for_sequences(monkeypatch):
    import random
    from ml.notation import builder
    seed = {"kind": "move", "fen": chess.STARTING_FEN, "prompt": "e4", "answer": "e2e4",
            "difficulty": 100, "explanation": ""}
    monkeypatch.setattr(builder, "choose", lambda *args: seed)
    monkeypatch.setattr(builder, "preferred_line", lambda fen: ("e2e4", "e7e5", "g1f3"))
    ex = builder.build(1100, random.Random(1))
    assert ex["kind"] == "sequence" and ex["engine_selected"]
    assert ex["sans"] == ["e4", "e5", "Nf3"]

def test_beginner_sequences_are_possible_and_gradual():
    from ml.notation.builder import solver_count
    class Fixed:
        def __init__(self, value): self.value = value
        def random(self): return self.value
    assert solver_count(0, Fixed(.1)) == 2
    assert solver_count(0, Fixed(.9)) == 1
    assert solver_count(600, Fixed(.2)) == 3
    assert solver_count(1200, Fixed(.9)) == 3
    assert solver_count(2200, Fixed(.9)) == 5
    assert score(0, 0, 30000, None, True, 0, learner_moves=2) > score(
        0, 0, 30000, None, True, 0, learner_moves=1)

def test_board_density_increases_gradually():
    import random
    import statistics
    from ml.notation.exercises import choose, density_target
    medians = []
    for rating in (0, 400, 800, 1200, 1600, 2000, 2400, 2800):
        rng = random.Random(17)
        sizes = [choose(rating, {}, rng)["pieces"] for _ in range(250)]
        median = statistics.median(sizes)
        assert abs(median - density_target(rating)[0]) <= 2
        medians.append(median)
    assert medians[0] <= 3
    assert all(1 <= b - a <= 5 for a, b in zip(medians, medians[1:]))

def test_notation_inventory_and_tutorial(client):
    stats = client.get("/api/notation/stats").json()
    assert stats["inventory"]["total"] > 100
    assert stats["inventory"]["solved"] == stats["inventory"]["mastered"] == 0
    profile = client.get("/api/coach/progress").json()["notation_progress"]
    assert profile == stats["inventory"]
    guide = client.get("/api/notation/tutorial").json()["sections"]
    assert len(guide) == 5 and all(len(s["examples"]) == 5 for s in guide)
    for section in guide:
        for example in section["examples"]:
            assert len(example["steps"]) >= 3
            for step in example["steps"]:
                assert step["text"] and step["fen"]
                if step["arrow"]:
                    assert chess.Move.from_uci(step["arrow"]) in chess.Board(step["fen"]).legal_moves

def test_illegal_notation_moves_do_not_end_attempt(client, monkeypatch):
    from ml.notation import service
    from ml.notation.builder import pool_key
    ex = {"kind": "sequence", "fen": chess.STARTING_FEN, "prompt": "e4 e5 Nf3",
          "sans": ["e4", "e5", "Nf3"], "moves": ["e2e4", "e7e5", "g1f3"],
          "answer": "e2e4", "difficulty": 600, "explanation": "Play e4 and Nf3."}
    monkeypatch.setattr(service, "select_exercise", lambda db, rating, rng: (ex, pool_key(ex), 0))
    first = client.post("/api/notation/next").json()
    assert first["sans"] == ["e4", "Nf3"]
    path = f"/api/notation/{first['id']}/answer"
    for illegal in ["e8e1", "e1e8", "e2e5", "not-a-move"]:
        assert client.post(path, json={"response": illegal}).status_code == 422
    assert client.get("/api/notation/stats").json()["active"]["id"] == first["id"]
    assert client.get("/api/notation/stats").json()["rating"] == 0
    assert client.post(path, json={"response": "e2e4"}).json()["ply"] == 2
    assert client.post(path, json={"response": "g1f3"}).json()["status"] == "correct"


def test_black_seed_is_presented_as_white():
    from ml.notation.builder import white_seed
    board = chess.Board()
    board.push_uci("e2e4")
    ex = {"kind": "move", "fen": board.fen(), "answer": "e7e5",
          "prompt": "e5", "difficulty": 0, "explanation": ""}
    result = white_seed(ex)
    assert chess.Board(result["fen"]).turn == chess.WHITE
    assert result["answer"] == "e2e4" and result["prompt"] == "e4"
