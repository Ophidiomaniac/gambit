from types import SimpleNamespace

import chess
import pytest

from ml.coaching import exploration, human_steps
from ml.coaching.service import CoachError


def test_move_description_reports_concrete_effects():
    board = chess.Board()
    text = exploration.move_description(board, chess.Move.from_uci("e2e4"))
    assert "pawn" in text and "e2" in text and "e4" in text
    board = chess.Board("7k/8/8/8/8/8/8/6RK w - - 0 1")
    text = exploration.move_description(board, chess.Move.from_uci("g1g8"))
    assert "check" in text


def test_exploration_rejects_illegal_move():
    with pytest.raises(CoachError):
        exploration.context(chess.STARTING_FEN, "e2e5")


def test_human_continuation_is_legal(monkeypatch):
    def predict(fen, self_elo, opponent_elo, count=3):
        board = chess.Board(fen)
        return {"moves": [{"uci": next(iter(board.legal_moves)).uci()}]}
    monkeypatch.setattr(human_steps.maia, "predict", predict)
    moves = human_steps.continuation(chess.STARTING_FEN, "e2e4", 1400)
    assert len(moves) == 4
    board = chess.Board()
    for uci in moves:
        board.push_uci(uci)


def test_human_steps_use_high_and_current_rating(monkeypatch):
    position = SimpleNamespace(steps=[{"title": "Played", "body": "Played", "line_id": None}])
    move = SimpleNamespace(fen_before=chess.STARTING_FEN, san="e4")
    db = SimpleNamespace(get=lambda model, key: position if model is human_steps.CoachPosition else move,
                         commit=lambda: None)
    monkeypatch.setattr(human_steps, "current_rating", lambda db: 1420)
    monkeypatch.setattr(human_steps.maia, "status", lambda: {"available": True})
    calls = []
    def predict(fen, self_elo, opponent_elo, count=3):
        calls.append((self_elo, opponent_elo, count))
        board = chess.Board(fen)
        return {"moves": [{"uci": m.uci()} for m in list(board.legal_moves)[:count]]}
    monkeypatch.setattr(human_steps.maia, "predict", predict)
    monkeypatch.setattr(human_steps, "continuation", lambda fen, first, elo: [first])
    monkeypatch.setattr(human_steps.study, "add_line", lambda db, aid, root, moves, kind, title:
                        SimpleNamespace(id=len(calls), root_ply=root, moves=moves, kind=kind,
                                        title=title, annotations=None))
    monkeypatch.setattr(human_steps, "narrate", lambda *args: None)
    result = human_steps.ensure(db, 1, 1)
    assert calls == [(2600, 2600, 3), (1420, 1420, 1)]
    assert len(result["steps"]) == 5
    assert all(s["human_rating"] == 1420 for s in result["steps"][1:])

def test_exploration_comment_and_saved_annotation(client, monkeypatch):
    from app.database import get_db
    from app.main import app
    from app.models import AnalyzedMove, GameAnalysis
    from app.study_models import StudyLine
    from ml.coaching import llm

    game = client.post("/api/library/games/import-pgn", json={
        "pgn": '[White "White"]\n[Black "Black"]\n[Result "*"]\n\n1. e4 *', "colour": "white"
    }).json()
    session = app.dependency_overrides[get_db]()
    db = next(session)
    try:
        run = GameAnalysis(game_id=game["id"], version=1, status="complete", mode="quick",
                           settings={"study_built": True, "rating_recorded": True}, total=1, completed=1)
        db.add(run)
        db.flush()
        board = chess.Board()
        before = board.fen()
        board.push_uci("e2e4")
        db.add(AnalyzedMove(analysis_id=run.id, ply=1, fen_before=before, fen_after=board.fen(),
                            san="e4", uci="e2e4", colour="white", move_number=1, before_score={},
                            after_score={}, lines=[], after_lines=[], label="Good", cp_loss=0, forced=False))
        db.commit()
        run_id = run.id
    finally:
        session.close()

    def analyse(request):
        board = chess.Board(request.fen)
        move = next(iter(board.legal_moves))
        return {"lines": [{"san": [board.san(move)], "uci": [move.uci()]}]}

    monkeypatch.setattr(exploration, "analyse", analyse)
    prompts = []

    def infer(task, facts):
        assert task == "exploration"
        prompts.append(facts)
        return [{"inference": "The pawn controls the centre.", "evidence": ["played"]}], "test-model"

    def stream(messages, **kwargs):
        assert kwargs["reasoning_effort"] == "none"
        import json
        assert json.loads(messages[-1]["content"])["inferences"][0]["evidence"] == ["played"]
        return iter(("The pawn ", "controls the centre."))

    monkeypatch.setattr(exploration.coach_chain, "infer", infer)
    monkeypatch.setattr(llm, "stream", stream)
    exploration.context.cache_clear()
    payload = {"root_ply": 0, "moves": ["e2e4"]}
    base = "/api/reviews/" + str(run_id)
    lines = client.post(base + "/explore", json=payload)
    assert lines.status_code == 200
    coach = client.post(base + "/explore/coach", json=payload)
    import json
    coach_events = [json.loads(line) for line in coach.text.splitlines()]
    assert "".join(e.get("text", "") for e in coach_events) == "The pawn controls the centre."
    assert coach_events[-1]["type"] == "done"
    opponent_move = client.post(base + "/explore/coach", json={"root_ply": 0, "moves": ["e2e4", "e7e5"]})
    assert opponent_move.status_code == 200
    for facts, mover, reply, san in [(prompts[0], "white", "black", "e4"), (prompts[1], "black", "white", "e5")]:
        assert facts["learner_colour"] == "white"
        assert facts["played"]["colour"] == mover and facts["played"]["san"] == san
        assert "control" in facts["played"]["facts"]
        assert facts["top_alternative"]["colour"] == mover
        assert facts["top_response"]["colour"] == reply
        assert facts["alternatives_to_played_move"][0][0]["colour"] == mover
        assert facts["responses_after_played_move"][0][0]["colour"] == reply
    annotation = {"ply": 1, "uci": "e2e4", "body": "The pawn controls the centre.", "model": "Local coach", "lines": lines.json()["lines"]}
    saved = client.post(base + "/branches", json={**payload, "annotations": [annotation]})
    assert saved.status_code == 200
    assert saved.json()["annotations"][0]["body"] == "The pawn controls the centre."
    assert client.post(base + "/explore", json={"root_ply": 0, "moves": ["e2e5"]}).status_code == 422


def test_review_preparation_reuses_existing_lines(client, monkeypatch):
    from app.database import get_db
    from app.main import app
    from app.models import AnalyzedMove, GameAnalysis
    from app.study_models import StudyLine
    from ml.coaching import study
    from sqlalchemy import func, select

    monkeypatch.setattr(study, "schedule", lambda *args: None)
    game = client.post("/api/library/games/import-pgn", json={
        "pgn": '[White "White"]\n[Black "Black"]\n[Result "*"]\n\n1. e4 *', "colour": "white"
    }).json()
    session = app.dependency_overrides[get_db]()
    db = next(session)
    try:
        run = GameAnalysis(game_id=game["id"], version=1, status="complete", mode="quick",
                           settings={"rating_recorded": True}, total=1, completed=1)
        db.add(run)
        db.flush()
        board = chess.Board()
        before = board.fen()
        board.push_uci("e2e4")
        db.add(AnalyzedMove(analysis_id=run.id, ply=1, fen_before=before, fen_after=board.fen(),
                            san="e4", uci="e2e4", colour="white", move_number=1, before_score={},
                            after_score={}, lines=[{"uci": ["d2d4"]}], after_lines=[],
                            label="Mistake", cp_loss=100, forced=False))
        db.commit()
        run_id = run.id
        first = study.add_line(db, run_id, 0, ["e2e4"], "coach_played", "Existing")
        db.commit()
        first_id = first.id
    finally:
        session.close()
    for _ in range(2):
        response = client.get(f"/api/reviews/{run_id}")
        assert response.status_code == 200
        assert response.json()["coaching"]["1"]["steps"][0]["line_id"] == first_id
        assert response.json()["coaching"]["1"]["steps"][0]["body"] == ""
    session = app.dependency_overrides[get_db]()
    db = next(session)
    try:
        assert db.scalar(select(func.count()).select_from(StudyLine).where(StudyLine.analysis_id == run_id)) == 2
    finally:
        session.close()


def test_wrong_move_hint_does_not_send_solution_or_fallback(monkeypatch):
    from ml.coaching import exploration
    data = {
        "fen_before": chess.STARTING_FEN,
        "fen": chess.Board().fen(),
        "san": "a3", "description": "a3 moves the pawn.",
        "before_lines": [{"uci": ["e2e4"], "san": ["e4"]}],
    }
    messages = exploration.hint_inputs(data)
    assert "e2e4" not in str(messages)
    assert '"e4"' not in str(messages)
    monkeypatch.setattr(exploration.coach_chain, "stream", lambda *args: iter(["Try e", "4 instead."]))
    import pytest
    with pytest.raises(exploration.llm.CoachUnavailable):
        list(exploration.stream_hint(data))
    monkeypatch.setattr(exploration.coach_chain, "stream", lambda *args: iter(["Consider central ", "control."]))
    assert "".join(exploration.stream_hint(data)) == "Consider central control."
