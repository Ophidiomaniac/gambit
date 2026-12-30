import chess
from ml.coaching.board_lesson import exploration_lesson, next_move_threat


def lesson(fen, san):
    board = chess.Board(fen)
    assert board.is_valid()
    return exploration_lesson(fen, board.parse_san(san).uci(), None)[0]


def markers(step):
    return [m["kind"] for p in step["parts"] for m in p.get("markers", [])]


def test_skewer_requires_non_losing_capture_behind():
    defended = lesson("7k/4p3/5p2/8/3n4/8/8/K1B5 w - - 0 1", "Bb2")
    undefended = lesson("7k/8/5p2/8/3n4/8/8/K1B5 w - - 0 1", "Bb2")
    assert "skewer" not in markers(defended)
    assert "skewer" in markers(undefended)


def test_pin_and_fork_have_distinct_markers():
    pin = lesson("8/8/5k2/8/3n4/8/8/K1B5 w - - 0 1", "Bb2")
    fork = lesson("7k/5r2/2q5/8/8/5N2/8/K7 w - - 0 1", "Ne5")
    assert "pin" in markers(pin)
    assert "fork" in markers(fork)


def test_spare_turn_mate_is_not_reported_as_a_current_insight():
    step = lesson("7k/8/5K2/6Q1/8/8/8/8 w - - 0 1", "Qg6")
    assert not any("gets another move" in p["text"] for p in step["parts"])
    assert not any(a["kind"] == "threat" for p in step["parts"] for a in p["arrows"])
