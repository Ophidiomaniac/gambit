from ml.coaching.board_phrases import NARRATION, capture_followups, narrate
from ml.coaching.board_lesson import exchange_sentences, move_intro


def test_recaptures_vary_without_losing_moves_or_result():
    moves = [("White", "Bxa4"), ("Black", "bxa4"), ("White", "Rxa4")]
    text = capture_followups(moves, "an even exchange")
    assert all(san in text for _, san in moves)
    assert text.count("can recapture") == 1
    assert text.endswith("leaving an even exchange.")


def test_hypothetical_and_exchange_templates_vary():
    assert len({move_intro("Black", "Nxc3", i) for i in range(5)}) == 5
    text = exchange_sentences([("Black", "Nxc3"), ("White", "Bxa4"),
                               ("Black", "bxa4"), ("White", "Rxa4")], 0, True)
    assert all(san in text for san in ("Nxc3", "Bxa4", "bxa4", "Rxa4"))
    assert text.endswith("leaving an even exchange.")
    assert "Then, if" not in text


def test_all_narration_categories_have_variations():
    assert all(len(set(variants)) >= 5 for variants in NARRATION.values())
    assert len({narrate("recapture", i, side="White", san="Rxa4") for i in range(3)}) == 3


def test_adjacent_recaptures_vary_across_parts():
    from ml.coaching.board_phrases import vary_adjacent_recaptures
    parts = [{"text": "White can recapture with Bxa4."},
             {"text": "Black can recapture with bxa4. White can recapture with Rxa4, leaving an even exchange."}]
    vary_adjacent_recaptures(parts)
    text = " ".join(p["text"] for p in parts)
    assert text.count("can recapture") == 2
    assert "can take back with bxa4" in text
    assert all(move in text for move in ("Bxa4", "bxa4", "Rxa4"))

def test_every_template_formats_with_its_fields():
    import string
    from ml.coaching.board_phrases import INSIGHT_TEMPLATES
    formatter = string.Formatter()
    for group in (NARRATION, INSIGHT_TEMPLATES):
        for variants in group.values():
            assert len(set(variants)) >= 5
            for template in variants:
                fields = {field: "sample" for _, field, _, _ in formatter.parse(template) if field}
                assert template.format(**fields)


def test_relative_pin_names_actual_pieces():
    import chess
    from ml.coaching.board_lesson import exploration_lesson
    board = chess.Board("k7/8/8/6q1/3QP3/8/8/K7 b - - 0 1")
    step = exploration_lesson(board.fen(), board.parse_san("Qg4").uci(), "Good")[0]
    text = step["text"]
    assert "white pawn on e4" in text
    assert "white queen on d4" in text
    assert "black queen on g4" in text
    assert "the piece on" not in text.lower()


def test_issue_context_does_not_repeat_an_already_explained_exchange():
    import chess
    from ml.coaching.board_lesson import issue_context
    board = chess.Board()
    for san in ("e4", "c5", "Nf3", "Nc6"):
        board.push_san(san)
    step = {"silent": False, "parts": [
        {"text": "White played d4.", "squares": [], "arrows": []},
        {"text": "Black can capture the pawn with cxd4. White can recapture with Nxd4.",
         "squares": [], "arrows": []}]}
    result = issue_context(step, board, board.parse_san("d4"), "Inaccuracy",
                           ["c5d4", "f3d4", "g8f6", "b1c3"])["text"]
    assert result.count("cxd4") == 1
    assert result.count("Nxd4") == 1
    assert "Nf6" in result and "Nc3" in result
    assert "inaccuracy" in result
    assert "replies with" not in result
