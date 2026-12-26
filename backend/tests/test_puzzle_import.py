import chess
from ml.puzzles.import_lichess import normalise


def test_lichess_row_starts_after_the_preface_move_and_keeps_attribution():
    row = ["00sHx", "q3k1nr/1pp1nQpp/3p4/1P2p3/4P3/B1PP1b2/B5PP/5K2 b k - 0 17",
           "e8d7 a2e6 d7d8 f7f8", "1760", "80", "83", "72",
           "mate mateIn2 middlegame short", "https://lichess.org/yyznGmXs/black#34",
           "Italian_Game", ""]
    puzzle = normalise(row)
    assert puzzle and puzzle["source"] == "lichess"
    board = chess.Board(puzzle["fen"])
    assert board.turn == chess.WHITE
    assert puzzle["last_uci"] == "e8d7"
    assert puzzle["solution"] == ["a2e6", "d7d8", "f7f8"]
    assert puzzle["themes"] == ["Mate in 2"]
    assert puzzle["source_id"] == "00sHx"


def test_lichess_quality_filter_rejects_low_popularity():
    row = ["id", "8/8/8/8/8/8/4k3/4K3 w - - 0 1", "e1e2", "1200", "80", "10", "500",
           "endgame", "https://lichess.org/abcdef", "", ""]
    assert normalise(row) is None
