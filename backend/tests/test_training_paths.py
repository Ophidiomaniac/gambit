import chess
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
    assert client.post("/api/training/puzzles/next", json={}).json()["id"] == first["id"]
    middle = client.post(f"/api/training/puzzles/{first['id']}", json={"move": "g1f3"}).json()
    assert middle["status"] == "active" and middle["last_uci"] == "b8c6"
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
    assert stats["themes"]["Development"] == {"attempts": 10, "solved": 1}
    assert not client.post("/api/training/puzzles/next", json={}).json()["calibration"]
    assert len(list(db.scalars(select(RatingEvent).where(RatingEvent.kind == "general_puzzle")))) == 10


def test_puzzle_hint_shows_only_piece_and_wrong_move_lowers_rating(client):
    db = next(app.dependency_overrides[get_db]())
    seed(db, 1)
    puzzle = client.post("/api/training/puzzles/next", json={}).json()
    hint = client.post(f"/api/training/puzzles/{puzzle['id']}/hint", json={}).json()
    assert hint == {"square": "g1", "hint_used": True}
    result = client.post(f"/api/training/puzzles/{puzzle['id']}", json={"move": "f2f3"}).json()
    assert result["status"] == "failed" and result["rating"] < puzzle["rating"]
    assert result["hint_used"] is True and result["solution"]


def test_revealing_solution_costs_more_than_wrong_answer():
    from types import SimpleNamespace
    from ml.puzzles import service
    class Sink:
        def add(self, _): pass
    puzzle = SimpleNamespace(id=1, rating=1200, themes=[])
    wrong = SimpleNamespace(id=1, rating_before=1200, calibration=False, hint_used=False)
    reveal = SimpleNamespace(id=2, rating_before=1200, calibration=False, hint_used=False)
    service.finish(Sink(), wrong, puzzle, False)
    service.finish(Sink(), reveal, puzzle, False, penalty=24)
    assert reveal.rating_after == wrong.rating_after - 24


def test_rating_change_depends_on_player_and_puzzle_ratings():
    from types import SimpleNamespace
    from ml.puzzles import service

    class Sink:
        def add(self, _):
            pass

    def change(player_rating, puzzle_rating, solved):
        puzzle = SimpleNamespace(id=1, rating=puzzle_rating, themes=[])
        attempt = SimpleNamespace(id=1, rating_before=player_rating, calibration=False, hint_used=False)
        service.finish(Sink(), attempt, puzzle, solved)
        return attempt.rating_after - player_rating

    assert [change(1200, rating, True) for rating in (1000, 1200, 1400)] == [8, 16, 24]
    assert [change(1200, rating, False) for rating in (1000, 1200, 1400)] == [-24, -16, -8]
    assert change(1400, 1200, True) < change(1200, 1200, True)
    assert change(1400, 1200, False) < change(1200, 1200, False)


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
    assert client.post(endpoint, json={"action": "next", "stage": 0}).json()["stage"] == 1
    assert client.post(endpoint, json={"action": "open", "stage": 3}).json()["hint"] is None
    assert client.post(endpoint, json={"action": "open"}).json()["stage"] == 3
    assert client.get("/api/training/endgames").json()[0]["completed"] == [0]


def test_move_themes_detect_fork_and_castling():
    board = chess.Board("4k3/3q3r/8/8/4N3/8/8/4K3 w - - 0 1")
    assert "Fork" in move_traits(board, chess.Move.from_uci("e4f6"))
    board = chess.Board()
    for san in "e4 e5 Nf3 Nc6 Bc4 Nf6".split(): board.push_san(san)
    assert "Castling" in move_traits(board, board.parse_san("O-O"))
