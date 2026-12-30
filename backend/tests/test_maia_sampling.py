import chess
from types import SimpleNamespace
from ml.human import maia
from ml.bots import service


def test_sampling_uses_uci_bestmove_not_ranked_pv(monkeypatch):
    calls = []
    class Engine:
        def configure(self, options):
            calls.append(options)
        def play(self, board, limit):
            return SimpleNamespace(move=chess.Move.from_uci("a2a3"))
        def analyse(self, *args, **kwargs):
            raise AssertionError("Sampled moves must use the UCI bestmove")
    monkeypatch.setattr(maia, "status", lambda: {"available": True})
    monkeypatch.setattr(maia, "_engine", Engine())
    result = maia.predict(chess.STARTING_FEN, 700, 700, count=1, sample=True, temperature=1.2)
    assert result["moves"][0]["uci"] == "a2a3"
    assert calls[0]["Temperature"] == 1.2
    assert calls[0]["SelfElo"] == 700


def test_bot_uses_broader_sampling_for_lower_ratings(monkeypatch):
    temperatures = []
    def predict(fen, self_elo, opponent_elo, **kwargs):
        temperatures.append(kwargs["temperature"])
        assert kwargs["sample"] is True
        return {"moves": [{"uci": "e2e4"}]}
    monkeypatch.setattr(service.maia, "predict", predict)
    monkeypatch.setattr(service, "_rng", SimpleNamespace(random=lambda: 1.0))
    for rating in (700, 1800):
        assert service.opponent_move(chess.Board(), "maia", rating).uci() == "e2e4"
    assert temperatures[0] > temperatures[1] == 1.0
