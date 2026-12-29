import chess
import pytest

from ml.coaching.tactics import phase


@pytest.mark.parametrize("pieces,expected", [
    ([chess.ROOK, chess.ROOK, chess.BISHOP, chess.KNIGHT], "endgame"),
    ([chess.QUEEN, chess.BISHOP, chess.KNIGHT], "endgame"),
    ([chess.QUEEN, chess.ROOK, chess.BISHOP], "endgame"),
    ([chess.QUEEN, chess.QUEEN], "opening"),
])
def test_endgame_material_boundary(pieces, expected):
    board = chess.Board.empty()
    board.set_piece_at(chess.E1, chess.Piece(chess.KING, chess.WHITE))
    board.set_piece_at(chess.E8, chess.Piece(chess.KING, chess.BLACK))
    for square, piece in zip([chess.A2, chess.B2, chess.C2, chess.D2], pieces):
        board.set_piece_at(square, chess.Piece(piece, chess.WHITE))
    assert phase(board) == expected
    board.fullmove_number = 15
    assert phase(board) == ("middlegame" if expected == "opening" else "endgame")
