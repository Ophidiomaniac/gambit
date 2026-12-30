import chess

from app import review_classifiers, review_pipeline


def test_board_classification_matches_serial():
    board = chess.Board()
    move = board.parse_san("e4")
    before = {"numeric": 0, "white_probability": .5}
    after = {"numeric": 10, "white_probability": .51}
    lines = [{"uci": [move.uci()]}]
    try:
        assert review_classifiers.classify_parallel(board, move, before, after, lines) == \
            review_pipeline.classify(board, move, before, after, lines)
    finally:
        review_classifiers.close()


def test_board_mode_uses_parallel_classifier_and_its_own_limits(monkeypatch):
    class Engine:
        id = {"name": "Test"}
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def configure(self, options): pass
    monkeypatch.setattr(review_pipeline.chess.engine.SimpleEngine, "popen_uci", lambda *a, **k: Engine())
    monkeypatch.setattr(review_pipeline.syzygy, "engine_options", lambda *a: {})
    monkeypatch.setattr(review_pipeline.adaptive, "deep_target", lambda *a: (None, None))
    monkeypatch.setattr(review_pipeline.review_classifiers, "classify_parallel", lambda *a: ("Best", 0, False))
    monkeypatch.setenv("GAMBIT_BOARD_STOCKFISH_WORKERS", "3")
    monkeypatch.setenv("GAMBIT_BOARD_STOCKFISH_VERIFY_WORKERS", "2")
    monkeypatch.setenv("GAMBIT_BOARD_CLASSIFY_WORKERS", "2")
    def evaluate(*args):
        return {"numeric": 0}, [{"uci": ["e2e4"]}]
    moves = [chess.Move.from_uci(s) for s in ("e2e4", "e7e5", "g1f3")]
    rows, stats = review_pipeline.analyse_game(chess.Board(), moves,
        {"mode": "deep", "coach_mode": "board"}, 1, evaluate, lambda *a: None)
    assert len(rows) == 3
    assert (stats["stockfish_workers"], stats["stockfish_verify_workers"],
            stats["classification_workers"]) == (3, 2, 2)
