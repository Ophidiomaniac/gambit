import chess
from ml.coaching import board_lesson as lesson


def test_recapture_follows_saved_engine_pv_not_legal_move_order(monkeypatch):
    before = chess.Board("rnbqkbnr/pp2pppp/3p4/1B6/2p1P3/5N2/PP1P1PPP/RNBQK2R b KQkq - 0 5")
    move = chess.Move.from_uci("c8d7")
    assert move in before.legal_moves
    after = before.copy()
    after.push(move)
    capture = chess.Move.from_uci("b5d7")
    after.push(capture)
    assert chess.Move.from_uci("e8d7") in after.legal_moves
    assert chess.Move.from_uci("d8d7") in after.legal_moves
    after.pop()
    monkeypatch.setattr(lesson, "best_move", lambda board: None)
    pv = ["b5d7", "d8d7", "d2d4"]
    trade = lesson.narrated_trade(after, capture, pv)
    assert trade["moves"] == ["b5d7", "d8d7"]
    assert trade["score"] == 0
    monkeypatch.setattr(lesson, "opponent_top_moves", lambda board: frozenset())
    monkeypatch.setattr(lesson, "top_moves", lambda board: frozenset())
    step = lesson.move_step(before, move, [{}], "played", chess.BLACK, set(), engine_line=pv)
    text = step["text"]
    assert "Qxd7" in text
    assert "Kxd7" not in text
    assert any(a["from"] == "d8" and a["to"] == "d7"
               for part in step["parts"] for a in part["arrows"])


def test_no_invented_recapture_when_engine_unavailable(monkeypatch):
    board = chess.Board("rnbqkbnr/pp2pppp/3p4/1B6/2p1P3/5N2/PP1P1PPP/RNBQK2R b KQkq - 0 5")
    board.push_uci("c8d7")
    monkeypatch.setattr(lesson, "best_move", lambda board: None)
    assert lesson.narrated_trade(board, chess.Move.from_uci("b5d7"), ["b5d7"]) is None
