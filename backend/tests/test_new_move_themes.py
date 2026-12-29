import chess
import pytest

from ml.tactics.traits import move_traits


@pytest.mark.parametrize("fen,san,theme", [
    ("6k1/8/8/8/8/8/8/R5K1 w - - 0 1", "Ra2", "Rook on open file"),
    ("6k1/p7/8/8/3P4/5N2/8/6K1 w - - 0 1", "Ne5", "Outpost"),
    ("6k1/8/8/3p4/8/4P3/8/6K1 w - - 0 1", "e4", "Pawn break"),
    ("6k1/8/8/2p5/3P4/2P5/8/6K1 w - - 0 1", "dxc5", "Doubled pawns"),
])
def test_new_theme(fen, san, theme):
    board = chess.Board(fen)
    assert theme in move_traits(board, board.parse_san(san))
