import threading
import time

import chess

from app import review_pipeline as pipeline


def test_positions_are_parallel_and_coaching_is_streamed(monkeypatch):
    monkeypatch.setenv("GAMBIT_STOCKFISH_WORKERS", "4")
    class Engine:
        id = {"name": "Test Stockfish"}
        def __enter__(self):
            return self
        def __exit__(self, *args):
            pass
        def configure(self, options):
            pass
    monkeypatch.setattr(pipeline.chess.engine.SimpleEngine, "popen_uci", lambda *a, **k: Engine())
    monkeypatch.setattr(pipeline.syzygy, "engine_options", lambda *a: {})
    monkeypatch.setattr(pipeline.adaptive, "reason", lambda *a: None)
    monkeypatch.setattr(pipeline.adaptive, "deep_target", lambda *a: (None, None))
    monkeypatch.setattr(pipeline, "classify", lambda *a: ("Good", 0, False))
    lock = threading.Lock()
    state = {"active": 0, "peak": 0, "searched": []}
    def evaluate(engine, board, settings, run_id):
        with lock:
            state["active"] += 1
            state["peak"] = max(state["peak"], state["active"])
            state["searched"].append(len(board.move_stack))
        time.sleep(.04)
        with lock:
            state["active"] -= 1
        return {"numeric": 0}, [{"uci": ["e2e4"]}]
    board = chess.Board()
    moves = [chess.Move.from_uci(m) for m in ("e2e4", "e7e5", "g1f3", "b8c6", "f1b5", "a7a6")]
    callbacks, scans = [], []
    def on_move(row, following):
        callbacks.append((row.ply, len(state["searched"])))
    rows, stats = pipeline.analyse_game(board, moves, {"mode": "deep", "multipv": 3}, 1, evaluate, on_move, scans.append)
    assert len(scans) == len(moves) + 1 and max(scans) == len(moves)
    assert state["peak"] >= 2
    assert sorted(state["searched"]) == list(range(len(moves) + 1))
    assert [r.ply for r in rows] == list(range(1, 7))
    assert stats["stockfish_workers"] == 4
    assert all(a.fen_after == b.fen_before for a, b in zip(rows, rows[1:]))


def test_deep_baseline_requires_depth_23():
    baseline = pipeline.adaptive.baseline({"mode": "deep"})
    assert baseline["seconds"] is None
    assert baseline["depth"] == 23


def test_pipeline_passes_evaluator_and_remaining_to_refinement(monkeypatch):
    monkeypatch.setenv("GAMBIT_STOCKFISH_WORKERS", "2")
    class Engine:
        id = {"name": "Test Stockfish"}
        def __enter__(self):
            return self
        def __exit__(self, *args):
            pass
        def configure(self, options):
            pass
    monkeypatch.setattr(pipeline.chess.engine.SimpleEngine, "popen_uci", lambda *a, **k: Engine())
    monkeypatch.setattr(pipeline.syzygy, "engine_options", lambda *a: {})
    monkeypatch.setattr(pipeline.adaptive, "deep_target", lambda *a: (28, "test"))
    monkeypatch.setattr(pipeline, "classify", lambda *a: ("Good", 0, False))
    calls = []
    def evaluate(engine, board, settings, run_id):
        return {"numeric": 0}, [{"uci": ["e2e4"], "depth": 23}]
    def refine(engine, evaluator, board, move, before, after, lines, settings, run_id, remaining):
        assert evaluator is evaluate
        assert remaining >= 0
        calls.append(move.uci())
        return None, 0
    monkeypatch.setattr(pipeline.adaptive, "refine", refine)
    moves = [chess.Move.from_uci("e2e4"), chess.Move.from_uci("e7e5")]
    rows, _ = pipeline.analyse_game(chess.Board(), moves, {"mode": "deep", "multipv": 3},
                                    1, evaluate, lambda *a: None)
    assert sorted(calls) == ["e2e4", "e7e5"]
    assert len(rows) == 2


def test_slow_first_position_does_not_block_later_moves(monkeypatch):
    monkeypatch.setenv("GAMBIT_STOCKFISH_WORKERS", "4")
    class Engine:
        id = {"name": "Test Stockfish"}
        def __enter__(self):
            return self
        def __exit__(self, *args):
            pass
        def configure(self, options):
            pass
    monkeypatch.setattr(pipeline.chess.engine.SimpleEngine, "popen_uci", lambda *a, **k: Engine())
    monkeypatch.setattr(pipeline.syzygy, "engine_options", lambda *a: {})
    monkeypatch.setattr(pipeline.adaptive, "deep_target", lambda *a: (None, None))
    monkeypatch.setattr(pipeline, "classify", lambda *a: ("Good", 0, False))
    later_move_ready = threading.Event()
    def evaluate(engine, board, settings, run_id):
        if not board.move_stack:
            assert later_move_ready.wait(3), "Later moves were blocked by the first position"
        return {"numeric": 0}, [{"uci": ["e2e4"]}]
    def on_move(row, following):
        if row.ply == 2:
            later_move_ready.set()
    moves = [chess.Move.from_uci(m) for m in ("e2e4", "e7e5", "g1f3", "b8c6")]
    rows, _ = pipeline.analyse_game(chess.Board(), moves, {"mode": "deep", "multipv": 3}, 1, evaluate, on_move)
    assert later_move_ready.is_set()
    assert [r.ply for r in rows] == [1, 2, 3, 4]


def test_four_verifications_run_concurrently(monkeypatch):
    monkeypatch.setenv("GAMBIT_STOCKFISH_WORKERS", "4")
    monkeypatch.setenv("GAMBIT_STOCKFISH_VERIFY_WORKERS", "4")
    class Engine:
        id = {"name": "Test Stockfish"}
        def __enter__(self):
            return self
        def __exit__(self, *args):
            pass
        def configure(self, options):
            pass
    monkeypatch.setattr(pipeline.chess.engine.SimpleEngine, "popen_uci", lambda *a, **k: Engine())
    monkeypatch.setattr(pipeline.syzygy, "engine_options", lambda *a: {})
    monkeypatch.setattr(pipeline.adaptive, "deep_target", lambda *a: (28, "test"))
    monkeypatch.setattr(pipeline, "classify", lambda *a: ("Good", 0, False))
    barrier = threading.Barrier(4, timeout=5)
    def refine(*args):
        barrier.wait()
        return None, 0
    monkeypatch.setattr(pipeline.adaptive, "refine", refine)
    def evaluate(*args):
        return {"numeric": 0}, [{"uci": ["e2e4"], "depth": 23}]
    moves = [chess.Move.from_uci(m) for m in ("e2e4", "e7e5", "g1f3", "b8c6")]
    rows, stats = pipeline.analyse_game(chess.Board(), moves, {"mode": "deep", "multipv": 3},
                                       1, evaluate, lambda *a: None)
    assert len(rows) == 4
    assert stats["stockfish_verify_workers"] == 4
