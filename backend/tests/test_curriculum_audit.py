import chess
import pytest
from sqlalchemy.orm import Session

from app.models import Activity
from ml.curriculum import verify
from ml.curriculum.stage_progress import stage_progress
from ml.endgames.course import BY_ID
from ml.endgames.extended import BLACK_STUDIES


def test_all_teaching_lines_are_legal():
    from ml.openings.course import BY_ID as openings
    from ml.learning.catalog import BY_ID as concepts
    for kind, catalog in (("opening", openings), ("concept", concepts)):
        for ident in catalog:
            for fen, sans in verify.lines(kind, ident):
                board = chess.Board(fen)
                for san in sans:
                    board.push_san(san)


def test_audit_records_side_and_flags_inferior_moves(monkeypatch):
    monkeypatch.setattr(verify, "lines", lambda *_: [(chess.STARTING_FEN, ("e4", "e5"))])
    monkeypatch.setattr(verify, "check_move", lambda fen, move: (
        ("e4", "d4", 120) if fen == chess.STARTING_FEN else ("e5", "e5", 0)))
    result = verify.audit("opening", "test")
    assert len(result["checks"]) == 2
    assert result["warnings"][0]["side"] == "white"
    assert result["checks"][1]["side"] == "black"
    assert result["warnings"][0]["fen"] == chess.STARTING_FEN


def test_new_endgames_have_valid_positions():
    for ident in ("lucena", "philidor", "rook-passer", "opposite-bishops", "wrong-bishop",
                  "queen-pawn", "triangulation", "connected-passers", "rook-versus-pawn"):
        for fen in BY_ID[ident][3]:
            board = chess.Board(fen)
            assert board.is_valid() and not board.is_game_over()
            assert board.turn == (ident not in BLACK_STUDIES)


def test_training_progress_counts_stages(client):
    before = client.get("/api/coach/progress").json()["training_progress"]["lesson_stages"]
    for path in ("/api/openings/scotch/session", "/api/training/endgames/lucena",
                 "/api/learning/pawn-breaks/session"):
        r = client.post(path, json={"action": "next", "stage": 0})
        assert r.status_code == 200, r.text
    after = client.get("/api/coach/progress").json()["training_progress"]["lesson_stages"]
    for key in ("opening_lessons", "endgame_lessons", "midgame_lessons"):
        assert after[key]["done"] == before[key]["done"] + 1
        assert after[key]["total"] > after[key]["done"]
    # Revisiting an already completed stage must not inflate the count.
    client.post("/api/openings/scotch/session", json={"action": "next", "stage": 0}).raise_for_status()
    final = client.get("/api/coach/progress").json()["training_progress"]["lesson_stages"]
    assert final == after
