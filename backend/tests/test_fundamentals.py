"""Keep the fundamentals coverage map and curated videos connected to real data."""
import re

import chess

from ml.curriculum.content import CONTENT
from ml.endgames.course import BY_ID as ENDGAMES
from ml.learning.catalog import BY_ID as CONCEPTS
from ml.openings.course import BY_ID as OPENINGS


def test_fundamentals_course_removed(client):
    assert all(lesson.category != "fundamentals" for lesson in CONCEPTS.values())
    assert "fundamentals_checklist" not in CONTENT
    assert client.get("/api/learning?category=fundamentals").status_code == 422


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
