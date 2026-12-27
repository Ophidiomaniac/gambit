import chess

from app.database import get_db
from app.main import app
from app.models import AnalyzedMove, GameAnalysis
from app.study_models import CoachPosition, StudyLine
from ml.coaching import evidence, study


def seed(client):
    game = client.post("/api/library/games/import-pgn", json={
        "pgn": '[White "White"]\n[Black "Black"]\n[Result "*"]\n\n1. e4 e5 *',
        "colour": "white",
    }).json()
    generator = app.dependency_overrides[get_db]()
    db = next(generator)
    try:
        run = GameAnalysis(game_id=game["id"], version=1, status="complete", mode="quick", settings={})
        db.add(run)
        db.flush()
        board = chess.Board()
        score = {"cp": 0, "mate": None, "numeric": 0, "white_probability": .5}
        for ply, uci in enumerate(("e2e4", "e7e5"), 1):
            move = chess.Move.from_uci(uci)
            before, san = board.fen(), board.san(move)
            colour = "white" if board.turn else "black"
            board.push(move)
            db.add(AnalyzedMove(analysis_id=run.id, ply=ply, fen_before=before, fen_after=board.fen(),
                san=san, uci=uci, colour=colour, move_number=1, before_score=score, after_score=score,
                lines=[{"uci": [uci], "cp": 0, "mate": None}], label="Mistake", cp_loss=150, forced=False))
        db.commit()
        return run.id
    finally:
        generator.close()


def test_coaching_steps_and_saved_branches(client):
    run = seed(client)
    review = client.get(f"/api/reviews/{run}").json()
    assert len(review["coaching"]["1"]["steps"]) == 2
    ids = {b["id"] for b in review["branches"]}
    assert review["coaching"]["1"]["steps"][0]["line_id"] in ids
    saved = client.post(f"/api/reviews/{run}/branches", json={"root_ply": 0, "moves": ["d2d4", "d7d5"]})
    assert saved.status_code == 200
    assert saved.json()["kind"] == "user"
    assert client.post(f"/api/reviews/{run}/branches", json={"root_ply": 0, "moves": ["e2e5"]}).status_code == 422
    assert client.post(f"/api/reviews/{run}/branches", json={"root_ply": 0, "moves": ["d2d4", "d7d5"]}).json()["id"] == saved.json()["id"]
    assert client.get(f"/api/reviews/{run}").json()["branches"][-1]["id"] == saved.json()["id"]


def test_reanalysis_preserves_user_branches(client, review_coach_model):
    run = seed(client)
    generator = app.dependency_overrides[get_db]()
    db = next(generator)
    game_id = db.get(GameAnalysis, run).game_id
    generator.close()
    saved = client.post(f"/api/reviews/{run}/branches", json={"root_ply": 0, "moves": ["d2d4"]}).json()
    response = client.post(f"/api/reviews/games/{game_id}", json={"mode": "quick"})
    assert response.status_code == 202 and response.json()["id"] == run
    review = client.get(f"/api/reviews/{run}").json()
    assert any(b["id"] == saved["id"] and b["kind"] == "user" for b in review["branches"])


def test_variations_stop_at_illegal_moves():
    assert evidence.variation(chess.STARTING_FEN, ["e2e4", "e2e3", "e7e5"]) == {"san": ["e4"], "uci": ["e2e4"]}


def test_refined_steps_are_cached_without_chat(client, monkeypatch, review_coach_model):
    run = seed(client)
    review = client.get(f"/api/reviews/{run}").json()
    gen = app.dependency_overrides[get_db]()
    db = next(gen)
    try:
        bind = db.get_bind()
    finally:
        gen.close()
    study.refine(run, None, bind)
    result = client.get(f"/api/reviews/{run}").json()
    assert result["coaching"]["1"]["model"] == "test-model"
    assert "White played e4." in result["coaching"]["1"]["steps"][0]["body"]
    assert client.post(f"/api/coach/reviews/{run}/moves/1/messages", json={"question": "Why?"}).status_code == 404


def test_game_rating_is_not_counted_twice_on_reanalysis(client, review_coach_model):
    from sqlalchemy import select
    from app.study_models import RatingEvent
    run = seed(client)
    review = client.get(f"/api/reviews/{run}").json()
    gen = app.dependency_overrides[get_db]()
    db = next(gen)
    try:
        game_id = db.get(GameAnalysis, run).game_id
    finally:
        gen.close()
    assert client.post(f"/api/reviews/games/{game_id}", json={"mode":"quick"}).status_code == 202
    gen = app.dependency_overrides[get_db]()
    db = next(gen)
    try:
        events = list(db.scalars(select(RatingEvent).where(RatingEvent.kind == "gambit")))
        assert len(events) == 1 and events[0].details["game_id"] == game_id
    finally:
        gen.close()


def test_coaching_must_finish_before_review_is_published(client, monkeypatch, review_coach_model):
    from ml.coaching import llm
    run = seed(client)
    # A failed model call leaves engine data intact and offers a coaching-only retry.
    def unavailable(*args, **kwargs):
        raise llm.CoachUnavailable("offline")
    monkeypatch.setattr(llm, "complete", unavailable)
    assert client.post(f"/api/reviews/{run}/coach/prepare", json={}).status_code == 202
    failed = client.get(f"/api/reviews/{run}").json()
    assert failed["status"] == "coach_failed"
    assert failed["moves"] == [] and "Retry coaching" in failed["error"]
    # Restore the two-stage model fixture after simulating the outage.
    import json
    def restored(messages, **kwargs):
        if kwargs.get("reasoning_effort") == "medium":
            refs = json.loads(messages[-1]["content"])["evidence"]
            return json.dumps({"inferences": [{"inference": "The centre changes.", "evidence": [next(iter(refs))]}]}), "test-model"
        return '{"wrong":"The move weakens the centre.","better":"The alternative develops a piece."}', "test-model"
    monkeypatch.setattr(llm, "complete", restored)
    assert client.post(f"/api/reviews/{run}/coach/prepare", json={}).status_code == 202
    ready = client.get(f"/api/reviews/{run}").json()
    assert ready["status"] == "complete" and len(ready["moves"]) == 2
    assert all(c["model"] == "test-model" for c in ready["coaching"].values())


def test_saved_coaching_runs_in_parallel(monkeypatch):
    import threading
    import time
    class FakeSession:
        def __init__(self, bind): pass
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def scalars(self, query): return range(8)
    lock = threading.Lock()
    counts = {"active": 0, "peak": 0, "finished": 0}
    def generate(*args):
        with lock:
            counts["active"] += 1
            counts["peak"] = max(counts["peak"], counts["active"])
        time.sleep(.03)
        with lock:
            counts["active"] -= 1
            counts["finished"] += 1
    monkeypatch.setenv("GAMBIT_COACH_WORKERS", "4")
    monkeypatch.setattr(study, "Session", FakeSession)
    monkeypatch.setattr(study, "refine_position", generate)
    study.refine(1, None, None, strict=True)
    assert counts["finished"] == 8 and counts["peak"] == 4

def test_review_sections_are_single_paragraphs_and_preserve_tactic():
    from types import SimpleNamespace
    board = chess.Board("3q3k/8/8/4N3/8/8/8/4K3 w - - 0 1")
    move = board.parse_san("Nf7+")
    facts = {"colour": "white", "move": "Nf7+", "after_fen": "",
             "played_move_facts": {"piece": "knight", "to": "f7",
                 "attacks_enemy_pieces_after": [{"piece": "king", "square": "h8"},
                                                {"piece": "queen", "square": "d8"}]},
             "reply": {"uci": ["h8g8", "f7d8"]}}
    after = board.copy()
    after.push(move)
    facts["after_fen"] = after.fen()
    played, alternative = study.preserve_review_lines(["The check forces a response."],
                                                        ["The engine prefers this move."], facts)
    assert "forks" in played[0] and "h8" in played[0] and "d8" in played[0]
    assert any("Kg8" in line and "Nxd8" in line for line in played)
    position = SimpleNamespace(steps=[{"line_id": 10}, {"line_id": 20}], model="board-rules")
    assert study.apply_explanation(position, SimpleNamespace(label="Great"),
                                   ([str(i) for i in range(6)], ["Alternative"], "test"))
    assert len(position.steps) == 2
    assert [s["line_ready"] for s in position.steps] == [True, True]
    assert [s["line_id"] for s in position.steps] == [10, 20]
    assert all(len(s["lines"]) == 1 and s["body"] for s in position.steps)
