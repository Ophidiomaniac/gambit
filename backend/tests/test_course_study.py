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
    from ml.curriculum.study_layout import layout, position_key
    plan = layout(kind, lesson)
    assert len(material) >= 1
    if plan is None:
        assert len(material) >= 4
        return
    assert len(material) == len(plan[0])
    shown = set()
    for chapter in material:
        assert len(chapter["paragraphs"]) >= 2
        positions = chapter["positions"]
        for slide in chapter["slides"]:
            assert slide["text"] and 0 <= slide["position"] < len(positions)
            if "move_ply" not in slide:
                continue
            board = chess.Board(positions[slide["before_position"]]["fen"])
            edge = (position_key(board), slide["uci"])
            assert edge not in shown
            shown.add(edge)
            move = chess.Move.from_uci(slide["uci"])
            assert move in board.legal_moves
            board.push(move)
            assert position_key(board) == position_key(chess.Board(positions[slide["position"]]["fen"]))
    from ml.curriculum.content import CONTENT
    expected = set()
    for case in CONTENT["study_examples"][kind][lesson]:
        board = chess.Board(case["fen"])
        for uci in case["moves"]:
            expected.add((position_key(board), uci))
            board.push_uci(uci)
    assert shown == expected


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


def test_study_cases_use_distinct_boards():
    from ml.curriculum.content import CONTENT
    for kind, lessons in CONTENT["study_examples"].items():
        for ident, cases in lessons.items():
            keys = [" ".join(case["fen"].split()[:4]) for case in cases]
            assert len(keys) == len(set(keys)), (kind, ident)
            assert len(keys) >= 3, (kind, ident)
            for case in cases:
                board = chess.Board(case["fen"])
                assert board.is_valid(), (kind, ident)
                for uci in case["moves"]:
                    move = chess.Move.from_uci(uci)
                    assert move in board.legal_moves, (kind, ident, uci)
                    board.push(move)


def test_study_has_no_background_coach_or_audit(client, monkeypatch):
    from ml.curriculum import verify
    def unexpected(*args, **kwargs):
        raise AssertionError("Study slides should be available without background work")
    monkeypatch.setattr(enrich, "schedule", unexpected)
    monkeypatch.setattr(verify, "schedule", unexpected)
    response = client.get("/api/course-study/opening/scotch")
    response.raise_for_status()
    from ml.curriculum.study_layout import layout
    assert len(response.json()["chapters"]) == len(layout("opening", "scotch")[0])
    assert "audit_status" not in response.json()


def test_guided_study_can_finish_without_quiz_answers(client):
    from ml.curriculum.study_layout import next_stage
    for path, kind, ident, stage, total in [
        ("/api/openings/scotch/session", "opening", "scotch", 4, 10),
        ("/api/learning/minority-attack/session", "concept", "minority-attack", 5, 9),
    ]:
        if next_stage(kind, ident, stage, total) != stage:
            continue
        response = client.post(path, json={"action": "finish_study", "stage": stage})
        response.raise_for_status()
        assert response.json()["stage"] == next_stage(kind, ident, stage + 1, total)
        assert stage in response.json()["completed"]


def test_scholars_mate_keeps_longest_lines_and_skips_redundant_stages():
    from ml.curriculum.study_layout import layout, next_stage
    groups, stages, hidden = layout("concept", "scholars-mate")
    assert groups == ((0, 2, 4), (1, 3, 5))
    assert len(stages) == 2 and set(hidden) == {2, 3, 4, 5}
    assert next_stage("concept", "scholars-mate", 2, 9) == 6


def test_screened_alternatives_are_legal():
    from ml.curriculum.content import CONTENT
    for lessons in CONTENT["study_examples"].values():
        for cases in lessons.values():
            for case in cases:
                board = chess.Board(case["fen"])
                comparisons = {item["ply"]: item for item in case.get("comparisons", [])}
                for ply, uci in enumerate(case["moves"]):
                    if ply in comparisons:
                        assert chess.Move.from_uci(comparisons[ply]["alternative_uci"]) in board.legal_moves
                    board.push_uci(uci)


def test_study_board_insight_uses_review_evidence(client, monkeypatch):
    from ml.coaching import board_lesson
    from ml.curriculum.study_slides import _board_study_step
    monkeypatch.setattr(board_lesson, "top_moves", lambda board: frozenset())
    monkeypatch.setattr(board_lesson, "opponent_top_moves", lambda board: frozenset())
    _board_study_step.cache_clear()
    try:
        chapter = chapters("opening", "scotch")[0]
        position = chapter["positions"][1]
        response = client.get("/api/course-study/opening/scotch/insight/0/0")
        response.raise_for_status()
        step = response.json()["steps"][0]
        assert step["frames"][-1]["fen"] == position["fen"]
        assert step["parts"] and step["parts"][0]["arrows"]
        assert response.json()["use_llm"] is False
        assert client.get("/api/course-study/opening/scotch/insight/0/-1").status_code == 422
        assert client.get("/api/course-study/opening/scotch/insight/99/0").status_code == 404
        before = chapter["positions"][0]["fen"]
        result = client.post("/api/course-study/move-insight", json={"fen": before, "uci": position["uci"]})
        assert result.json()["steps"][0] == step
        assert client.post("/api/course-study/move-insight", json={"fen": before, "uci": "a1a8"}).status_code == 422
    finally:
        _board_study_step.cache_clear()


def test_study_narration_cues_are_grounded_in_position():
    from ml.curriculum.study_slides import study_text_cues
    board = chess.Board()
    for san in ("e4", "e5", "Bc4", "Nc6", "Qh5"):
        board.push_san(san)
    text = "The queen and bishop threaten f7 together. The black king is on e8."
    cues = study_text_cues(board, text)
    arrows = [arrow for cue in cues for arrow in cue["arrows"]]
    assert {"from": "h5", "to": "f7", "kind": "attack"} in arrows
    assert {"from": "c4", "to": "f7", "kind": "attack"} in arrows
    assert any("e8" in cue["squares"] for cue in cues)
    assert all(0 <= cue["start"] < cue["end"] <= len(text) for cue in cues)


def test_opponent_blocked_line_uses_positive_framing(monkeypatch):
    from ml.coaching import board_lesson
    board = chess.Board()
    for san in ("e4", "e5", "Bc4", "Nc6", "Qh5"):
        board.push_san(san)
    monkeypatch.setattr(board_lesson, "blocked_slider_lines",
                        lambda before, after, move: [(chess.H5, chess.G6, chess.QUEEN, chess.WHITE)])
    monkeypatch.setattr(board_lesson, "top_moves", lambda b: frozenset())
    monkeypatch.setattr(board_lesson, "opponent_top_moves", lambda b: frozenset())
    move = chess.Move.from_uci("g7g6")
    after = board.copy()
    frame = board_lesson.frame(after, move)
    step = board_lesson.move_step(board, move, [frame], "played", board.turn, set())
    blocked = [p for p in step["parts"] if "white queen" in p["text"].lower() and "diagonal" in p["text"]]
    assert blocked and blocked[0]["tone"] == "positive"
    assert not blocked[0]["text"].startswith("But ")
