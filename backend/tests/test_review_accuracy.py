from datetime import datetime

import chess

from app.database import get_db
from app.main import app
from app.models import AnalyzedMove, Game, GameAnalysis


def test_library_and_review_accuracy_use_player_and_phase(client):
    gen = app.dependency_overrides[get_db]()
    db = next(gen)
    try:
        games = []
        for i in range(2):
            game = Game(source_key=f"accuracy-{i}", source="pgn", pgn="1. e4 e5 *",
                        played_at=datetime(2025, 1, i + 1), white="White", black="Black",
                        white_result="draw", black_result="draw", time_control="600",
                        rated=False, owner_colour="black", owner_outcome="draw")
            db.add(game)
            db.flush()
            games.append(game)
        run = GameAnalysis(game_id=games[0].id, version=1, status="complete", mode="quick",
                           settings={"study_built": True, "rating_recorded": True})
        db.add(run)
        db.flush()
        board = chess.Board()
        for ply, san, label in [(1, "e4", "Best"), (2, "e5", "Good")]:
            move = board.parse_san(san)
            before = board.fen()
            side = "white" if board.turn else "black"
            board.push(move)
            db.add(AnalyzedMove(analysis_id=run.id, ply=ply, fen_before=before, fen_after=board.fen(),
                                san=san, uci=move.uci(), colour=side, move_number=1,
                                before_score={}, after_score={}, lines=[], label=label,
                                cp_loss=0, forced=False))
        for ply, fen, san, label in [
            (3, "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 15", "Nf3", "Best"),
            (4, "8/8/8/4k3/8/8/3P4/4K3 w - - 0 30", "d4", "Blunder"),
        ]:
            position = chess.Board(fen)
            move = position.parse_san(san)
            position.push(move)
            db.add(AnalyzedMove(analysis_id=run.id, ply=ply, fen_before=fen, fen_after=position.fen(),
                                san=san, uci=move.uci(), colour="white", move_number=ply,
                                before_score={}, after_score={}, lines=[], label=label, cp_loss=0, forced=False))
        db.commit()
        library = {g["id"]: g for g in client.get("/api/library/games").json()["games"]}
        assert library[games[0].id]["accuracy"] == 50
        assert library[games[1].id]["accuracy"] is None
        response = client.get(f"/api/reviews/{run.id}")
        response.raise_for_status()
        review = response.json()
        assert review["accuracy"] == {"white": 66.7, "black": 50}
        assert review["phase_accuracy"]["white"] == {"opening": 100, "middlegame": 100, "endgame": 0}
        assert review["phase_accuracy"]["black"]["opening"] == 50
    finally:
        gen.close()
