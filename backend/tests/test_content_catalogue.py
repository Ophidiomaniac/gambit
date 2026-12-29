"""Regression checks for the shared curriculum and its interactive views."""
import chess

from ml.curriculum.audit_catalog import collect
from ml.curriculum.content import CONTENT
from ml.curriculum.difficulty import RATINGS
from ml.curriculum.notes import OPENINGS, ENDGAMES
from ml.endgames.course import BY_ID as ENDGAME_IDS
from ml.openings.course import BY_ID as OPENING_IDS
from ml.openings.curriculum import COMPARISONS, EXTRA_EXAMPLES, examples_for, reading


def test_shared_catalogue_coverage():
    assert CONTENT["schema_version"] == 1
    assert set(OPENINGS) == set(OPENING_IDS)
    assert set(ENDGAMES) == set(ENDGAME_IDS)
    assert set(OPENING_IDS) == set(CONTENT["openings"]["details"])
    assert set(OPENING_IDS) == set(COMPARISONS)
    assert all(value in OPENING_IDS or value in EXTRA_EXAMPLES for value in COMPARISONS.values())
    assert all(ident in RATINGS for ident in (*OPENING_IDS, *ENDGAME_IDS))


def test_every_opening_reading_replays():
    for lesson in OPENING_IDS.values():
        for stage in (0, 1, 7):
            assert reading(lesson, stage)
            for example in examples_for(lesson, stage):
                for position in example["positions"]:
                    assert chess.Board(position["fen"]).is_valid()


def test_all_catalogue_positions_and_lines():
    moves, lessons = collect()
    assert moves and len(lessons) >= 100
