import chess
import pytest
from ml.coaching.positional_themes import positional_themes
from ml.coaching.board_lesson import exploration_lesson


@pytest.mark.parametrize("fen,uci,theme,marker", [
    ("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1", "e1g1", "Castling", "castle"),
    ("7k/8/8/3P4/8/8/8/K7 w - - 0 1", "d5d6", "Passed pawn", "passed"),
    ("7k/8/8/3p4/8/4P3/8/K7 w - - 0 1", "e3e4", "Pawn break", "break"),
    ("7k/8/8/8/3P4/5N2/8/K7 w - - 0 1", "f3e5", "Outpost", "outpost"),
    ("7k/8/8/4p3/3P4/4P3/8/K7 w - - 0 1", "d4e5", "Doubled pawns", "pawns"),
    ("4k3/8/8/8/8/8/4B3/K3R3 w - - 0 1", "e2b5", "Double check", "double_check"),
])
def test_contextual_themes(fen, uci, theme, marker):
    before = chess.Board(fen)
    move = chess.Move.from_uci(uci)
    assert move in before.legal_moves
    after = before.copy(stack=False)
    after.push(move)
    observations = positional_themes(before, after, move)
    assert any(t["theme"] == theme and t["marker"][1] == marker for t in observations)
    step = exploration_lesson(fen, uci, None)[0]
    assert any(m["kind"] == marker for p in step["parts"] for m in p.get("markers", []))


def test_rook_file_and_outpost_are_contextual():
    board = chess.Board("7k/8/8/8/8/8/8/KR6 w - - 0 1")
    move = board.parse_san("Rb2")
    after = board.copy()
    after.push(move)
    assert any(t["theme"] == "Rook on open file" for t in positional_themes(board, after, move))
    board = chess.Board("7k/8/3p4/8/3P4/5N2/8/K7 w - - 0 1")
    move = board.parse_san("Ne5")
    after = board.copy()
    after.push(move)
    assert not any(t["theme"] == "Outpost" for t in positional_themes(board, after, move))

def test_retreat_does_not_report_control_of_vacated_square(monkeypatch):
    from ml.coaching import board_lesson
    board = chess.Board("7k/8/8/8/4n3/3P4/8/K7 b - - 0 1")
    monkeypatch.setattr(board_lesson, "opponent_top_moves", lambda _: frozenset({"d3e4"}))
    step = board_lesson.exploration_lesson(board.fen(), "e4f6", None)[0]
    assert "escaping the attack" in step["text"]
    assert "central control of e4" not in step["text"]
    assert not any(a["to"] == "e4" and a["kind"] in ("control", "defend")
                   for part in step["parts"] for a in part["arrows"])


def test_vacated_center_is_not_a_new_control_target(monkeypatch):
    from ml.coaching import board_lesson
    board = chess.Board("7k/8/8/8/4n3/8/8/K7 b - - 0 1")
    monkeypatch.setattr(board_lesson, "opponent_top_moves", lambda _: frozenset({"d3e4"}))
    step = board_lesson.exploration_lesson(board.fen(), "e4f6", None)[0]
    assert "central control of e4" not in step["text"]
    assert not any(a["to"] == "e4" and a["kind"] == "control"
                   for part in step["parts"] for a in part["arrows"])

def test_defense_sentence_has_one_article():
    board = chess.Board("r6k/pp6/8/1P6/8/8/8/7K b - - 0 1")
    step = exploration_lesson(board.fen(), "a7a6", None)[0]
    assert "black pawn on a6" in step["text"] and ("under attack" in step["text"].lower() or "is attacked" in step["text"].lower())
    assert "The the " not in step["text"]

def test_duplicate_articles_are_repaired_in_saved_and_new_coach_text():
    from ml.coaching.board_lesson import normalize_coach_data
    for colour in ("white", "black"):
        for piece in ("pawn", "knight", "bishop", "rook", "queen", "king"):
            data = {"steps": [{"text": f"The the {colour} {piece} is under attack.",
                               "parts": [{"text": f"Defend the the {colour} {piece}."}]}]}
            clean = normalize_coach_data(data)
            assert clean["steps"][0]["text"] == f"The {colour} {piece} is under attack."
            assert clean["steps"][0]["parts"][0]["text"] == f"Defend the {colour} {piece}."
            assert normalize_coach_data(clean) == clean
