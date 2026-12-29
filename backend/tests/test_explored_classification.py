import chess

from ml.coaching import exploration


def test_explored_move_uses_existing_engine_scores(monkeypatch):
    calls = []

    def analyse(request):
        board = chess.Board(request.fen)
        calls.append(board.fen())
        moves = ["e2e4", "d2d4"] if board.turn else ["a7a6"]
        return {"lines": [{"cp": 30 if board.turn else 15, "mate": None,
                           "uci": [uci], "san": [board.san(chess.Move.from_uci(uci))]}
                          for uci in moves]}

    exploration.context.cache_clear()
    exploration._cached_position_analysis.cache_clear()
    monkeypatch.setattr(exploration, "analyse", analyse)
    try:
        result = exploration.context(chess.STARTING_FEN, "a2a3")
        assert result["label"] == "Excellent"
        assert result["score"]["cp"] == 15
        assert 0 < result["score"]["white_probability"] < 1
        assert len(calls) == 2
        assert result["lines"][0]["uci"] == ["a7a6"]
    finally:
        exploration.context.cache_clear()
        exploration._cached_position_analysis.cache_clear()


def test_consecutive_explorations_reuse_previous_position(monkeypatch):
    calls = []

    def analyse(request):
        board = chess.Board(request.fen)
        calls.append(board.fen())
        move = next(iter(board.legal_moves))
        return {"lines": [{"cp": 0, "mate": None, "uci": [move.uci()], "san": [board.san(move)]}]}

    exploration.context.cache_clear()
    exploration._cached_position_analysis.cache_clear()
    monkeypatch.setattr(exploration, "analyse", analyse)
    try:
        first = exploration.context(chess.STARTING_FEN, "e2e4")
        second = exploration.context(first["fen"], "e7e5")
        assert calls == [chess.STARTING_FEN, first["fen"], second["fen"]]
        assert second["before_lines"] == first["lines"]
    finally:
        exploration.context.cache_clear()
        exploration._cached_position_analysis.cache_clear()
