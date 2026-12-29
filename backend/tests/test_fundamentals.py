"""Keep the fundamentals coverage map and curated videos connected to real data."""
import re

import chess

from ml.curriculum.content import CONTENT
from ml.endgames.course import BY_ID as ENDGAMES
from ml.learning.catalog import BY_ID as CONCEPTS
from ml.openings.course import BY_ID as OPENINGS


def test_fundamentals_coverage_map(client):
    known = set(ENDGAMES) | set(CONCEPTS) | set(OPENINGS) | {"notation:tutorial"}
    checklist = CONTENT["fundamentals_checklist"]
    assert len(checklist) >= 17
    for topic, lessons in checklist.items():
        assert lessons and set(lessons) <= known, topic
    assert all(lesson.id in CONTENT["study_notes"]["concepts"]
               for lesson in CONCEPTS.values() if lesson.category == "fundamentals")
    response = client.get("/api/learning/coverage")
    response.raise_for_status()
    assert len(response.json()) == len(checklist)
    assert all(lesson["title"] for topic in response.json() for lesson in topic["lessons"])


def test_fundamental_examples_are_legal_and_notated_correctly():
    for lesson in CONCEPTS.values():
        if lesson.category != "fundamentals":
            continue
        for example in lesson.examples:
            board = chess.Board(example.setup[4:]) if example.setup.startswith("fen:") else chess.Board()
            if not example.setup.startswith("fen:"):
                for san in example.setup.split():
                    board.push_san(san)
            assert board.is_valid(), lesson.id
            for san in example.line.split():
                move = board.parse_san(san)
                assert board.san(move) == san, (lesson.id, san, board.san(move))
                board.push(move)


def test_miscellaneous_watches(client):
    response = client.get("/api/learning/watches")
    response.raise_for_status()
    videos = response.json()
    assert len(videos) >= 9
    assert not {"ej_fnsdsksA", "B_pwkYeRrlU", "pOjzvVVrxWw", "851pCMJv2Sg"} & {v["id"] for v in videos}
    assert len({v["id"] for v in videos}) == len(videos)
    for video in videos:
        assert re.fullmatch(r"[A-Za-z0-9_-]{11}", video["id"])
        assert all(video.get(key) for key in ("title", "creator", "topic", "description"))
    assert client.get("/api/learning?category=fundamentals").status_code == 200
