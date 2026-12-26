import hashlib
from datetime import datetime, timedelta
import chess

from app.database import get_db
from app.main import app
from app.models import Activity, AnalyzedMove, Game, GameAnalysis
from app.study_models import CoachPosition, StudyLine
from ml.coaching import retention, progress
from sqlalchemy import select, func


def test_batch_retention_preserves_results_and_solved_puzzles(client):
    gen = app.dependency_overrides[get_db]()
    db = next(gen)
    try:
        for i in range(30):
            game = Game(source_key=hashlib.sha256(str(i).encode()).hexdigest(), source="pgn",
                        pgn="1. e4 *", played_at=datetime(2025, 1, 1) + timedelta(days=i),
                        white="You", black="Other", white_result="win", black_result="loss",
                        time_control="600", rated=False, owner_colour="white", owner_outcome="win", opening="Test")
            db.add(game)
            db.flush()
            run = GameAnalysis(game_id=game.id, version=1, status="complete", mode="quick",
                               settings={}, finished_at=datetime(2025, 1, 1) + timedelta(days=i))
            db.add(run)
            db.flush()
            board = chess.Board()
            before = board.fen()
            board.push_uci("e2e4")
            db.add(AnalyzedMove(analysis_id=run.id, ply=1, fen_before=before, fen_after=board.fen(),
                                san="e4", uci="e2e4", colour="white", move_number=1,
                                before_score={}, after_score={}, label="Blunder", cp_loss=200, forced=False,
                                lines=[{"uci": ["d2d4"], "san": ["d4"], "cp": 0}]))
            if i < 10:
                db.add(Activity(event_key=f"solved:{i}", kind="game_puzzle_solved",
                                details={"analysis_id": run.id, "ply": 1}, count=1))
        db.commit()
        retention.enforce(db)
        assert db.scalar(select(func.count()).select_from(GameAnalysis)) == 20
        assert db.scalar(select(func.count()).select_from(Game)) == 30
        assert db.scalar(select(func.count()).select_from(Activity).where(Activity.kind == "archived_game")) == 10
        report = progress.report(db)
        assert len(report["game_results"]) == 30
        assert report["openings"]["Test"]["wins"] == 30
        assert report["training_progress"]["game_puzzles"] == {"total": 30, "solved": 10, "remaining": 20}
        assert sum(p["moves"] for p in report["phases"].values()) == 30
        assert retention.archived(db, hashlib.sha256(b"0").hexdigest())
        old_game = db.scalar(select(Game).where(Game.source_key == hashlib.sha256(b"0").hexdigest()))
        assert old_game.pgn == "1. e4 *"
        library = client.get("/api/library/games", params={"limit": 100}).json()["games"]
        assert next(g for g in library if g["id"] == old_game.id)["analysis_status"] is None
        # Reanalysing a retained game replaces its summary in reports.
        rerun = GameAnalysis(game_id=old_game.id, version=1, status="complete", mode="quick",
                             settings={}, finished_at=datetime(2026, 1, 1))
        db.add(rerun)
        db.flush()
        board = chess.Board()
        before = board.fen()
        board.push_uci("e2e4")
        db.add(AnalyzedMove(analysis_id=rerun.id, ply=1, fen_before=before, fen_after=board.fen(),
                            san="e4", uci="e2e4", colour="white", move_number=1,
                            before_score={}, after_score={}, label="Blunder", cp_loss=200, forced=False,
                            lines=[{"uci": ["d2d4"], "san": ["d4"], "cp": 0}]))
        db.commit()
        report = progress.report(db)
        assert len(report["game_results"]) == 30
        assert report["openings"]["Test"]["wins"] == 30
        assert sum(p["moves"] for p in report["phases"].values()) == 30
    finally:
        gen.close()
