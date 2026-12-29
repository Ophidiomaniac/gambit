from datetime import datetime, timedelta
import chess
from sqlalchemy import select

from app.database import get_db
from app.main import app
from app.models import Activity, AnalyzedMove, Game, GameAnalysis
from ml.coaching import progress, retention
from ml.coaching.opening_stats import family


def test_opening_family_groups_variations():
    assert family("Scandinavian Defense Mieses Kotroc Variation 3.Nc3") == "Scandinavian Defense"
    assert family("Queens Pawn Opening Zukertort Chigorin Variation 3.Bf4") == "Queen's Pawn Opening"
    assert family("Philidor Defense 3.Nc3") == "Philidor Defense"
    assert family("King's Indian Attack") != family("King's Indian Defense")
    assert family(None, "1. e4 c5 2. Nf3 *") == "Sicilian Defense"


def test_archiving_and_reanalysis_replace_each_games_statistics(client):
    gen = app.dependency_overrides[get_db]()
    db = next(gen)
    try:
        games, runs = [], []
        for i, (colour, opening) in enumerate([
            ("white", "Scandinavian Defense Mieses Kotroc Variation 3.Nc3"),
            ("white", "Scandinavian Defense 3.Nc3"),
            ("black", "Scandinavian Defense Main Line"),
        ]):
            game = Game(source_key=f"game-{i}", source="pgn", pgn="1. e4 e5 *",
                        played_at=datetime(2025, 1, 1) + timedelta(days=i), white="White",
                        black="Black", white_result="win", black_result="loss", time_control="600",
                        rated=False, owner_colour=colour, owner_outcome="win" if i == 0 else "loss",
                        opening=opening)
            db.add(game)
            db.flush()
            run = GameAnalysis(game_id=game.id, version=1, status="complete", mode="quick",
                               settings={}, finished_at=game.played_at)
            db.add(run)
            db.flush()
            add_move(db, run.id, colour, "Blunder")
            games.append(game)
            runs.append(run)
        db.commit()
        before = progress.report(db)
        assert before["analyzed_games"] == 3
        assert before["opening_report"]["white"][0] == {
            "name": "Scandinavian Defense", "games": 2, "wins": 1, "draws": 0, "losses": 1}
        assert before["opening_report"]["black"][0]["games"] == 1
        assert before["retained_labels"]["Blunder"] == 3
        assert sum(row["labels"].get("Blunder", 0) for row in before["move_class_history"]) == 3
        assert all(row["date"] for row in before["move_class_history"])

        old_id = runs[0].id
        retention.archive(db, runs[0])
        db.commit()
        archived = progress.report(db)
        for key in ("analyzed_games", "opening_report", "phases", "retained_labels", "retained_moves", "game_results"):
            if key == "game_results":
                assert len(archived[key]) == len(before[key])
            else:
                assert archived[key] == before[key]

        # An archived game remains counted while its new review is running.
        rerun = GameAnalysis(game_id=games[0].id, version=1, status="running", mode="quick", settings={})
        db.add(rerun)
        db.flush()
        assert progress.report(db)["retained_labels"]["Blunder"] == 3
        add_move(db, rerun.id, "white", "Best")
        rerun.status = "complete"
        db.commit()
        changed = progress.report(db)
        assert changed["analyzed_games"] == 3
        assert changed["opening_report"] == before["opening_report"]
        assert changed["retained_labels"]["Blunder"] == 2
        assert changed["retained_labels"]["Best"] == 1
        assert sum(row["labels"].get("Best", 0) for row in changed["move_class_history"]) == 1
        assert len(changed["move_class_history"]) == 3
        assert sum(x["errors"] for x in changed["phases"].values()) == 2

        # Evicting it again keeps one summary with the replacement results.
        retention.archive(db, rerun)
        db.commit()
        final = progress.report(db)
        assert final["analyzed_games"] == 3
        assert final["retained_labels"] == changed["retained_labels"]
        assert final["opening_report"] == changed["opening_report"]
        assert len(db.scalars(select(Activity).where(Activity.kind == "archived_game")).all()) == 1

        # An in-place reanalysis keeps its previous statistics while running.
        runs[1].status = "running"
        db.commit()
        assert progress.report(db)["retained_labels"] == final["retained_labels"]
    finally:
        gen.close()


def add_move(db, run_id, colour, label):
    board = chess.Board()
    if colour == "black":
        board.push_san("e4")
    before = board.fen()
    move = chess.Move.from_uci("e2e4" if colour == "white" else "e7e5")
    san = board.san(move)
    board.push(move)
    db.add(AnalyzedMove(analysis_id=run_id, ply=1 if colour == "white" else 2,
        fen_before=before, fen_after=board.fen(), san=san, uci=move.uci(), colour=colour,
        move_number=1, before_score={}, after_score={}, label=label, cp_loss=0, forced=False,
        lines=[], after_lines=[]))
    db.flush()


def test_reanalyzed_puzzle_is_only_counted_once(client):
    from ml.coaching import training
    gen = app.dependency_overrides[get_db]()
    db = next(gen)
    try:
        game = Game(source_key="repeat", source="pgn", pgn="1. e4 *",
                    played_at=datetime(2025, 1, 1), white="White", black="Black",
                    white_result="win", black_result="loss", time_control="600",
                    rated=False, owner_colour="white", owner_outcome="win", opening="King's Pawn Opening")
        db.add(game)
        db.flush()
        def review(run_id):
            run = GameAnalysis(id=run_id, game_id=game.id, version=1, status="complete", mode="quick", settings={})
            db.add(run)
            db.flush()
            add_move(db, run.id, "white", "Blunder")
            move = db.get(AnalyzedMove, (run.id, 1))
            move.lines = [{"uci": ["d2d4"], "san": ["d4"], "cp": 0}]
            db.add(Activity(event_key="solved:" + str(run.id), kind="game_puzzle_solved", count=1,
                            details={"analysis_id": run.id, "ply": 1}))
            db.flush()
            return run
        first = review(100)
        retention.archive(db, first)
        db.commit()
        second = review(101)
        db.commit()
        report = progress.report(db)
        assert report["training_progress"]["game_puzzles"] == {"total": 1, "solved": 1, "remaining": 0}
        assert list(training.pool(db)) == []
        retention.archive(db, second)
        db.commit()
        assert progress.report(db)["training_progress"]["game_puzzles"] == {"total": 1, "solved": 1, "remaining": 0}
    finally:
        gen.close()
