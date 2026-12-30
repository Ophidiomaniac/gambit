import chess

from ml.curriculum.content import CONTENT
from ml.curriculum.study import chapters
from ml.learning.catalog import BY_ID
from ml.learning.courses import compiled
from ml.learning.drills import EXTRA


def test_minor_piece_lesson_has_replayable_contrasts():
    lesson = BY_ID["minor-piece-decisions"]
    assert lesson.category == "calculation"
    examples = (*lesson.examples, *EXTRA[lesson.id])
    assert len(examples) == 4
    for example in examples:
        fen, _, moves = compiled(example)
        board = chess.Board(fen)
        assert board.is_valid()
        for uci in moves:
            assert chess.Move.from_uci(uci) in board.legal_moves
            board.push_uci(uci)
    study = chapters("concept", lesson.id)
    from ml.curriculum.study_layout import layout
    assert len(study) == len(layout("concept", lesson.id)[0]) <= 6
    assert all(c["positions"] and c["slides"] for c in study)
    assert {chess.Board(c["positions"][0]["fen"]).turn for c in study} == {chess.WHITE, chess.BLACK}
    for chapter in CONTENT["study_notes"]["minor_piece_decisions"]:
        example = chapter["example"]
        board = chess.Board(example["setup"][4:])
        for san in example["line"].split():
            board.push_san(san)


def test_minor_piece_lesson_contrasts_are_legal():
    examples = [
        ("5rk1/pp3ppp/4n3/8/2B5/8/PP3PPP/5RK1 w - - 0 1", "Bxe6 fxe6"),
        ("5rk1/ppp2ppp/8/4p3/3n4/2B1PR2/PP3PPP/6K1 w - - 0 1", "Rf4 exf4"),
        ("6k1/pp3p1p/8/2p1p1p1/3pPn2/3P4/PPP2PBP/6K1 b - - 0 1", "Nxg2 Kxg2"),
        ("8/p5kp/4p3/3n4/P1B4P/8/6K1/8 w - - 0 1", "Bxd5 exd5"),
    ]
    for fen, line in examples:
        board = chess.Board(fen)
        for san in line.split():
            board.push_san(san)
