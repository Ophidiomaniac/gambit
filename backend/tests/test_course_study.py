import chess
import pytest

from ml.curriculum import enrich
from ml.curriculum.notes import OPENINGS, ENDGAMES, MIDDLEGAMES, CONCEPT_NOTES
from ml.curriculum.study import chapters
from ml.openings.course import BY_ID as OPENINGS_BY_ID
from ml.endgames.course import BY_ID as ENDGAMES_BY_ID
from ml.learning.catalog import BY_ID as CONCEPTS
from ml.learning.drills import EXTRA
from ml.learning.courses import compiled


def test_curriculum_coverage():
    assert set(OPENINGS) == set(OPENINGS_BY_ID)
    assert set(ENDGAMES) == set(ENDGAMES_BY_ID)
    assert {k for k, v in CONCEPTS.items() if v.category == "midgame"} == set(MIDDLEGAMES)
    assert set(CONCEPTS) == set(MIDDLEGAMES) | set(CONCEPT_NOTES)


@pytest.mark.parametrize("lesson", EXTRA)
def test_extra_middlegame_drills(lesson):
    for example in EXTRA[lesson]:
        fen, _, moves = compiled(example)
        assert chess.Board(fen).is_valid()
        assert moves


def test_middlegame_practice_has_multiple_positions(client):
    lesson = "minority-attack"
    path = f"/api/learning/{lesson}/session"
    response = client.post(path, json={"action": "open", "stage": 6})
    response.raise_for_status()
    assert response.json()["unit_count"] == 2
    for example in (CONCEPTS[lesson].examples[0], EXTRA[lesson][0]):
        for move in compiled(example)[2][::2]:
            response = client.post(path, json={"action": "move", "stage": 6, "move": move})
            response.raise_for_status()
    assert response.json()["done"]
    assert response.json()["unit"] == 1


@pytest.mark.parametrize("kind,lesson", [
    *(("opening", k) for k in OPENINGS_BY_ID),
    *(("endgame", k) for k in ENDGAMES_BY_ID),
    *(("concept", k) for k in CONCEPTS),
])
def test_study_chapters_and_replays(kind, lesson):
    material = chapters(kind, lesson)
    assert len(material) >= 4
    for chapter in material:
        assert len(chapter["paragraphs"]) >= 2
        assert chapter["question"] and chapter["answer"]
        positions = chapter["positions"]
        assert chess.Board(positions[0]["fen"]).is_valid()
        board = chess.Board(positions[0]["fen"])
        for position in positions[1:]:
            move = chess.Move.from_uci(position["uci"])
            assert move in board.legal_moves
            assert board.san(move) == position["san"]
            board.push(move)
            assert board.fen() == position["fen"]


def test_study_read_progress(client, monkeypatch):
    monkeypatch.setattr(enrich, "schedule", lambda *args, **kwargs: None)
    path = "/api/course-study/opening/scotch"
    assert client.get(path).json()["read"] == []
    assert client.post(path + "/read", json={"chapter": 1}).json()["read"] == [1]
    assert client.post(path + "/read", json={"chapter": 1}).json()["read"] == [1]
    assert client.post(path + "/read", json={"chapter": 20}).status_code == 422
    assert client.get(path).json()["read"] == [1]
    assert client.get("/api/course-study/concept/nonexistent").status_code == 404


def test_coach_supplement_validation():
    assert enrich.parse_notes('{"notes":["Check the strongest defensive reply before committing."]}', 1)
    with pytest.raises(ValueError):
        enrich.parse_notes('{"notes":["Play Nf3 and then visit https://example.com for more."]}', 1)
    with pytest.raises(ValueError):
        enrich.parse_notes('{"notes":[]}', 4)


def test_coach_retry_keeps_completed_chapters(isolated_database, monkeypatch):
    from app.database import get_db
    from app.main import app
    from sqlalchemy.orm import Session
    import json

    session_gen = app.dependency_overrides[get_db]()
    session = next(session_gen)
    bind = session.get_bind()
    key = enrich.cache_key("endgame", "retry-test")
    material = [{"title": title, "paragraphs": ["Study the position."],
                 "question": None, "answer": None} for title in ("First", "Second")]
    monkeypatch.setattr(enrich, "chapters", lambda *_: material)
    calls = []
    def generate(task, data):
        title = data["chapters"][0]["title"]
        calls.append(title)
        if title == "Second" and calls.count("Second") <= 2:
            return "invalid output", "test"
        return json.dumps({"notes": ["Bring the king closer before advancing the pawn."]}), "test"
    monkeypatch.setattr(enrich.coach_chain, "generate", generate)
    try:
        enrich.generate(bind, "endgame", "retry-test", key)
        session.expire_all()
        status, notes = enrich.status(session, "endgame", "retry-test")
        assert status == "unavailable" and notes[0] and notes[1] is None
        enrich.generate(bind, "endgame", "retry-test", key)
        session.expire_all()
        status, notes = enrich.status(session, "endgame", "retry-test")
        assert status == "ready" and all(notes)
        assert calls == ["First", "Second", "Second", "Second"]
    finally:
        session_gen.close()
        enrich._failed.pop(key, None)
