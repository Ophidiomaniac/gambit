import chess
import chess.engine
from ml.bots import service


def test_maia_blunder_probability_decreases_to_zero():
    assert service.blunder_probability(600) == 0.15
    assert service.blunder_probability(1500) > service.blunder_probability(2200) > 0
    assert service.blunder_probability(2500) == service.blunder_probability(2600) == 0
    assert service.blunder_probability(0) == 0.15


def test_maia_only_uses_verified_legal_blunder(monkeypatch):
    board = chess.Board()
    best = chess.Move.from_uci("e2e4")
    bad = chess.Move.from_uci("f2f3")
    score = lambda cp: chess.engine.PovScore(chess.engine.Cp(cp), chess.WHITE)

    class FakeEngine:
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def configure(self, options): pass
        def analyse(self, board, limit, **kwargs):
            if "root_moves" not in kwargs:
                return {"pv": [best], "score": score(30)}
            return [{"pv": [bad], "score": score(-250)}]

    monkeypatch.setattr(service.chess.engine.SimpleEngine, "popen_uci", lambda *a, **k: FakeEngine())
    assert service.blunder_candidate(board) == bad
    monkeypatch.setattr(service, "blunder_candidate", lambda _: bad)
    monkeypatch.setattr(service, "_rng", type("Rng", (), {"random": lambda self: 0.01})())
    assert service.opponent_move(board, "maia", 600) == bad


def test_maia_falls_back_when_no_blunder_is_available(monkeypatch):
    board = chess.Board()
    best = chess.Move.from_uci("e2e4")
    monkeypatch.setattr(service, "blunder_candidate", lambda _: None)
    monkeypatch.setattr(service, "_rng", type("Rng", (), {"random": lambda self: 0.01})())
    monkeypatch.setattr(service.maia, "predict", lambda *a, **k: {"moves": [{"uci": best.uci()}]})
    assert service.opponent_move(board, "maia", 600) == best
    monkeypatch.setattr(service, "blunder_candidate", lambda _: (_ for _ in ()).throw(AssertionError()))
    assert service.opponent_move(board, "maia", 2500) == best
