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
