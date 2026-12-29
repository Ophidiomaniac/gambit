import chess
import pytest

from app.classification import classify, decisive_pawn_sacrifice, genuine_offer, mate_in_one


def score(cp, probability):
    return {"numeric": cp, "white_probability": probability}


def test_pawn_capture_in_game_is_not_brilliant():
    board = chess.Board("r3kb1r/pppq1pp1/2n1bn1p/1B1pp3/4P3/2NP1N2/PPP2PPP/R1BQR1K1 w kq - 0 9")
    move = board.parse_san("exd5")
    lines = [
        {"uci": ["e4d5", "f6d5", "f3e5", "d5c3"], **score(503, .88205)},
        {"uci": ["f3e5"], **score(499, .88038)},
    ]
    label, _, _ = classify(board, move, score(503, .88205), score(496, .879), lines)
    assert label == "Best"


@pytest.mark.parametrize("fen,played,mate", [
    ("r1k5/pppN2p1/1q5p/2b5/1nP3Q1/3P4/PP3PPP/R1B1R1K1 w - - 7 20", "Nxb6+", "Re8#"),
    ("r2k4/ppp3p1/1N5p/2b5/1nP3Q1/3P4/PP3PPP/R1B1R1K1 w - - 0 21", "Nxa8", "Qd7#"),
])
def test_missed_mate_overrides_even_a_good_capture(fen, played, mate):
    board = chess.Board(fen)
    assert board.san(mate_in_one(board)).endswith("#")
    move = board.parse_san(played)
    lines = [{"uci": [board.parse_san(mate).uci()], **score(9999, .99966)}]
    assert classify(board, move, score(9999, .99966), score(9999, .99966), lines)[0] == "Miss"
    assert classify(board, board.parse_san(mate), score(9999, .99966), score(9999, .99966), lines)[0] != "Miss"


def test_real_pawn_offer_in_middlegame_cannot_be_brilliant():
    board = chess.Board("6k1/pp3ppp/8/4n3/3P4/2P3P1/PP3P1P/6K1 w - - 0 1")
    move = board.parse_san("f3")
    assert genuine_offer(board, move)
    assert not decisive_pawn_sacrifice(board, move)
    lines = [{"uci": [move.uci(), "e5f3", "g1f1", "f3g5"]}]
    assert classify(board, move, score(100, .59869), score(100, .59869), lines)[0] != "Brilliant"


def test_pawn_ending_requires_verified_immediate_win(monkeypatch):
    from ml.endgames import syzygy
    board = chess.Board("7k/1P6/K5p1/8/7P/8/8/8 w - - 0 1")
    move = board.parse_san("h5")
    assert genuine_offer(board, move)
    monkeypatch.setattr(syzygy, "tables", lambda: None)
    assert not decisive_pawn_sacrifice(board, move)

    class WinningTable:
        def probe_wdl(self, position):
            return -2

    monkeypatch.setattr(syzygy, "tables", lambda: WinningTable())
    assert decisive_pawn_sacrifice(board, move)


@pytest.mark.parametrize("colour", [chess.WHITE, chess.BLACK])
@pytest.mark.parametrize("gap,expected", [(0.14, "Best"), (0.16, "Great"), (0.20, "Great")])
def test_great_requires_expected_points_gap(colour, gap, expected):
    board = chess.Board()
    if colour == chess.BLACK:
        board.push_san("e4")
    move = board.parse_san("a3" if colour else "a6")
    alternative = board.parse_san("h3" if colour else "h6")
    before = score(100, .65 if colour else .35)
    second = score(0, .65 - gap if colour else .35 + gap)
    lines = [{"uci": [move.uci()], **before}, {"uci": [alternative.uci()], **second}]
    assert classify(board, move, before, before, lines)[0] == expected


def test_static_exchange_distinguishes_sacrifice_and_even_trade():
    from app.classification import static_exchange
    board = chess.Board("k7/6p1/8/4P3/4N3/8/8/K7 w - - 0 1")
    assert static_exchange(board, board.parse_san("Nf6")) == -2
    board = chess.Board("k7/8/2p5/3p4/4P3/8/8/K7 w - - 0 1")
    assert static_exchange(board, board.parse_san("exd5")) == 0


def test_brilliant_requires_soundness_and_another_sound_option():
    board = chess.Board("k7/6p1/8/4P3/4N3/8/8/K7 w - - 0 1")
    move = board.parse_san("Nf6")
    alternative = board.parse_san("Kb1")
    def lines(best, second):
        return [{"uci": [move.uci()], **score(300, best)},
                {"uci": [alternative.uci()], **score(0, second)}]
    assert classify(board, move, score(300, .80), score(300, .75), lines(.80, .72))[0] == "Brilliant"
    assert classify(board, move, score(100, .60), score(100, .59), lines(.60, .57))[0] != "Brilliant"
    assert classify(board, move, score(300, .80), score(300, .75), lines(.80, .50))[0] == "Great"
    assert classify(board, move, score(300, .80), score(300, .75), lines(.80, .72)[:1])[0] != "Brilliant"


def test_brilliant_excludes_forced_legal_move():
    from app.classification import only_sound_move
    board = chess.Board("7k/6Q1/6K1/8/8/8/8/8 b - - 0 1")
    assert board.legal_moves.count() <= 1
    assert only_sound_move(board, [])
