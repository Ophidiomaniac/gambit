import chess
import pytest

from ml.endgames.course import BY_ID, TECHNIQUES, analysis


@pytest.mark.parametrize("course_id", ["ladder-mate", "bishop-pair-mate", "bishop-knight-mate", "two-knights-mate"])
def test_mating_positions_are_valid_and_engine_can_find_the_idea(course_id):
    course = BY_ID[course_id]
    assert TECHNIQUES[course_id]
    for fen in course[3]:
        board = chess.Board(fen)
        assert board.is_valid() and not board.is_game_over()
        choices = analysis(fen)
        assert choices and chess.Move.from_uci(choices[0][0]) in board.legal_moves
        if course_id == "two-knights-mate":
            board.push_uci(choices[0][0])
            assert board.is_checkmate()


def test_two_knights_explains_the_lone_king_limitation():
    assert "cannot force mate" in BY_ID["two-knights-mate"][2]
