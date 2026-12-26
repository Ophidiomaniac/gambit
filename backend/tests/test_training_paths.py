import chess
import pytest
from sqlalchemy import select
from app.database import get_db
from app.main import app
from app.puzzle_models import Puzzle, PuzzleAttempt
from app.study_models import RatingEvent
from ml.endgames.course import COURSES
from ml.tactics.traits import move_traits


def seed(db, count=12):
    for i in range(count):
        db.add(Puzzle(fingerprint=f"test-{i}", fen="rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2",
                      last_uci="e7e5", solution=["g1f3", "b8c6", "f1b5"], themes=["Development"],
                      rating=900+i*50))
    db.commit()


def test_puzzles_resume_multi_move_and_calibrate(client):
    db = next(app.dependency_overrides[get_db]())
    seed(db)
    first = client.post("/api/training/puzzles/next", json={}).json()
    assert first["last_uci"] == "e7e5" and first["solver_moves"] == 2 and not first["themes"]
    assert 900 <= first["puzzle_rating"] <= 1450 and not first["solution"]
    assert first["history"] == [{"fen": first["fen"], "last_uci": "e7e5"}]
    assert first["goal"] == "Find a sequence that improves your position."
    assert client.post("/api/training/puzzles/next", json={}).json()["id"] == first["id"]
    middle = client.post(f"/api/training/puzzles/{first['id']}", json={"move": "g1f3"}).json()
    assert middle["status"] == "active" and middle["last_uci"] == "b8c6"
    assert len(middle["history"]) == 3 and middle["history"][-1]["fen"] == middle["fen"]
    assert middle["before_reply"]["last_uci"] == "g1f3"
    assert chess.Board(middle["before_reply"]["fen"]).turn == chess.BLACK
    result = client.post(f"/api/training/puzzles/{first['id']}", json={"move": "f1b5"}).json()
    assert result["status"] == "solved" and result["rating"] > 1200
    assert result["rating_change"] == result["rating"] - first["rating"]
    assert client.post(f"/api/training/puzzles/{first['id']}", json={"give_up": True}).json()["status"] == "solved"
    for _ in range(9):
        p = client.post("/api/training/puzzles/next", json={}).json()
        assert p["calibration"]
        client.post(f"/api/training/puzzles/{p['id']}", json={"give_up": True}).raise_for_status()
    stats = client.get("/api/training/puzzles").json()
    assert stats["calibration_done"] == 10 and stats["attempts"] == 10
    assert stats["themes"]["Positional improvement"] == {"attempts": 10, "solved": 1, "correct": 1}
    assert not client.post("/api/training/puzzles/next", json={}).json()["calibration"]
    assert len(list(db.scalars(select(RatingEvent).where(RatingEvent.kind == "general_puzzle")))) == 10


@pytest.mark.parametrize(("actions", "expected"), [
    (["wrong", "wrong"], 0),
    (["hint"], -3),
    (["wrong", "hint"], -3),
    (["hint", "wrong", "wrong"], -6),
    (["hint", "wrong", "reveal"], -9),
])
def test_puzzle_retries_and_help_rating(client, actions, expected):
    db = next(app.dependency_overrides[get_db]())
    seed(db, 1)
    puzzle = client.post("/api/training/puzzles/next", json={}).json()
    endpoint = f"/api/training/puzzles/{puzzle['id']}"
    for action in actions:
        if action == "hint":
            assert client.post(endpoint + "/hint", json={}).json() == {"square": "g1", "hint_used": True}
        elif action == "wrong":
            wrong = client.post(endpoint, json={"move": "f2f3"}).json()
            assert wrong["status"] == "active" and wrong["wrong_move"]
            assert wrong["rating_change"] is None and not wrong["solution"]
            assert chess.Board(wrong["fen"]).piece_at(chess.F3) == chess.Piece(chess.PAWN, chess.WHITE)
            assert client.post("/api/training/puzzles/next", json={}).json()["fen"] == wrong["fen"]
            assert client.post(endpoint, json={"move": "g1f3"}).status_code == 409
            retry = client.post(endpoint, json={"retry": True}).json()
            assert retry["fen"] == puzzle["fen"] and not retry["wrong_move"]
    if "reveal" in actions:
        result = client.post(endpoint, json={"give_up": True}).json()
        assert result["status"] == "failed" and result["solution"]
    else:
        client.post(endpoint, json={"move": "g1f3"}).raise_for_status()
        result = client.post(endpoint, json={"move": "f1b5"}).json()
        assert result["status"] == "solved"
    assert result["rating_change"] == expected
    assert client.get("/api/training/puzzles").json()["attempts"] == 1


def test_rating_change_depends_on_player_and_puzzle_ratings():
    from types import SimpleNamespace
    from ml.puzzles import service

    class Sink:
        def add(self, _):
            pass

    def change(player_rating, puzzle_rating, *, hint_used=False, wrong_after_hint=False, solved=True):
        puzzle = SimpleNamespace(id=1, rating=puzzle_rating, themes=["Positional improvement"],
                                 fen=chess.STARTING_FEN, solution=["g1f3"])
        attempt = SimpleNamespace(id=1, rating_before=player_rating, calibration=False,
                                  hint_used=hint_used, had_wrong_move=wrong_after_hint,
                                  wrong_after_hint=wrong_after_hint)
        service.finish(Sink(), attempt, puzzle, solved)
        return attempt.rating_after - player_rating

    assert [change(1200, rating) for rating in (1000, 1200, 1400)] == [8, 16, 24]
    assert change(1400, 1200) < change(1200, 1200)
    assert change(1200, 1063) == 10
    assert change(1200, 1063, hint_used=True) == -2
    assert change(1200, 1063, hint_used=True, wrong_after_hint=True) == -4
    assert change(1200, 1063, solved=False) == -6
    assert change(1200, 1400, solved=False) == -14


def test_puzzle_objectives_give_a_small_theme_hint():
    from types import SimpleNamespace
    from ml.puzzles.service import objective
    def goal(theme):
        return objective(SimpleNamespace(themes=[theme], fen=chess.STARTING_FEN, solution=["g1f3"]))
    assert goal("Mate in 1") == "Find a forced checkmate in one move."
    assert goal("Mate in 2") == "Find a forced checkmate in two moves."
    assert goal("Material gain") == "Find a sequence that wins material."
    assert goal("Trade") == "Find a favourable exchange."


def test_puzzle_theme_tags_a_direct_rook_trade():
    from ml.puzzles.themes import puzzle_themes
    fen = "r2r2k1/8/8/8/8/8/8/R2R2K1 w - - 0 1"
    assert puzzle_themes(fen, ["d1d8", "a8d8"]) == ["Exchange"]


def test_inactive_generated_puzzles_are_excluded_from_the_bank(client):
    db = next(app.dependency_overrides[get_db]())
    seed(db)
    rows = list(db.scalars(select(Puzzle).order_by(Puzzle.id)))
    rows[0].active = False
    db.commit()
    stats = client.get("/api/training/puzzles").json()
    assert stats["sources"]["generated"] == len(rows) - 1
    assert stats["available"] == len(rows) - 1
    puzzle = client.post("/api/training/puzzles/next", json={}).json()
    attempt = db.scalar(select(PuzzleAttempt).order_by(PuzzleAttempt.id.desc()))
    assert attempt.puzzle_id != rows[0].id


def test_game_practice_does_not_change_puzzle_or_gambit_rating(client):
    from types import SimpleNamespace
    from ml.coaching.training import rating_update
    db = next(app.dependency_overrides[get_db]())
    rating_update(db, SimpleNamespace(analysis_id=1, ply=2), True, "a"*32)
    rating_update(db, SimpleNamespace(analysis_id=1, ply=2), True, "a"*32)
    db.commit()
    assert not list(db.scalars(select(RatingEvent)))
    assert client.get("/api/training/puzzles").json()["attempts"] == 0


def test_endgames_are_valid_and_navigation_is_saved(client, monkeypatch):
    from ml.endgames import course
    for c in COURSES:
        for fen in c[3]:
            assert chess.Board(fen).is_valid()
    monkeypatch.setattr(course, "analysis", lambda fen: [(next(iter(chess.Board(fen).legal_moves)).uci(), 0)])
    endpoint = "/api/training/endgames/queen-mate"
    assert client.post(endpoint, json={"action": "open"}).json()["stage"] == 0
    for stage in range(5):
        assert client.post(endpoint, json={"action": "next", "stage": stage}).json()["stage"] == stage + 1
    assert client.post(endpoint, json={"action": "open", "stage": 7}).json()["hint"] is None
    assert client.post(endpoint, json={"action": "open"}).json()["stage"] == 7
    assert client.get("/api/training/endgames").json()[0]["completed"] == list(range(5))


def test_move_themes_detect_fork_and_castling():
    board = chess.Board("4k3/3q3r/8/8/4N3/8/8/4K3 w - - 0 1")
    assert "Fork" in move_traits(board, chess.Move.from_uci("e4f6"))
    board = chess.Board()
    for san in "e4 e5 Nf3 Nc6 Bc4 Nf6".split(): board.push_san(san)
    assert "Castling" in move_traits(board, board.parse_san("O-O"))
