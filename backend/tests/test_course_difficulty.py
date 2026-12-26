import chess

from ml.curriculum.difficulty import RATINGS, difficulty
from ml.endgames.course import BY_ID as ENDGAMES
from ml.learning.catalog import BY_ID as CONCEPTS
from ml.openings.course import BY_ID as OPENINGS
from ml.openings.extra import LINE_NOTES, TACTICAL_BRANCHES, BRANCHES
from ml.openings.details import DETAILS


def test_every_lesson_has_a_recommended_difficulty():
    assert set(RATINGS) == set(OPENINGS) | set(ENDGAMES) | set(CONCEPTS)
    for rating in RATINGS.values():
        assert 1 <= rating["level"] <= 5
        assert rating["label"] and rating["reason"]


def test_catalogues_default_to_easiest_first(client):
    for endpoint in ("/api/openings", "/api/training/endgames", "/api/learning"):
        response = client.get(endpoint)
        response.raise_for_status()
        items = response.json()
        keys = [(x["difficulty"]["level"], x["difficulty"]["order"]) for x in items]
        assert keys == sorted(keys)
        for item in items:
            assert item["difficulty"] == difficulty(item["id"])


def test_new_opening_branches_are_playable():
    for collection in (LINE_NOTES, TACTICAL_BRANCHES, BRANCHES):
        for ident, branches in collection.items():
            for title, line, explanation in branches:
                board = chess.Board()
                for san in line.split():
                    board.push_san(san)
                assert title and explanation and board.is_valid()
    for ident in ("bishops", "two-knights", "deutz", "rousseau"):
        assert ident in OPENINGS
        assert len(DETAILS[ident][3]) >= 3
        assert len(DETAILS[ident][4]) >= 2
