import chess
import chess.engine
from app.classification import classify, score_data


def test_review_deduplicates_reply_recapture_and_threat_description():
    from types import SimpleNamespace
    from ml.coaching import evidence
    from ml.coaching.study import preserve_review_lines
    board = chess.Board()
    board.push_san("e4")
    board.push_san("e5")
    move = chess.Move.from_uci("d2d4")
    after = board.copy()
    after.push(move)
    score = {"cp": 0, "mate": None, "numeric": 0, "white_probability": .5}
    row = SimpleNamespace(fen_before=board.fen(), fen_after=after.fen(), uci=move.uci(),
        san=board.san(move), colour="white", move_number=2, label="Good", cp_loss=0,
        forced=False, lines=[{"uci": [move.uci()]}],
        after_lines=[{"uci": ["e5d4", "d1d4"]}], before_score=score, after_score=score)
    facts = evidence.position_evidence(row, rich=True)
    played = ["White played d4, attacking the black pawn on e5.",
              "Black can reply with exd4.",
              "In the suggested line, Black can play exd4, then White can capture the pawn on d4 with Qxd4.",
              "After Black captures with exd4, White can recapture with Qxd4, attacking a7, d7 and g7."]
    kept, _ = preserve_review_lines(played, ["White could improve with Nf3."], facts)
    assert "Black can reply with exd4." not in kept
    assert sum("exd4" in line and "Qxd4" in line for line in kept) == 1
    assert any("a7, d7 and g7" in line for line in kept)


def test_classification_uses_mover_perspective():
    board = chess.Board()
    before = score_data(chess.engine.PovScore(chess.engine.Cp(350), chess.WHITE))
    after = score_data(chess.engine.PovScore(chess.engine.Cp(0), chess.WHITE))
    lines = [{**before, "uci": ["e2e4"]}]
    assert classify(board, chess.Move.from_uci("a2a3"), before, after, lines)[0] == "Miss"
    assert classify(board, chess.Move.from_uci("e2e4"), before, after, lines)[0] == "Book"


def test_hanging_bishop_that_wins_the_queen_is_brilliant():
    # Study position, White's 17.Bxg5. The bishop can be taken, but the best
    # continuation declines it and wins Black's queen with Bxe7+.
    board = chess.Board("rnb2rk1/pp2qp2/2p1pn1p/4N1p1/2BP3B/2Q3R1/PPP2P1P/2KR4 w - - 0 17")
    before = score_data(chess.engine.PovScore(chess.engine.Cp(851), chess.WHITE))
    after = score_data(chess.engine.PovScore(chess.engine.Cp(1161), chess.WHITE))
    lines = [{**before, "uci": ["h4g5", "f6e4", "g5e7"]},
             {**before, "uci": ["e5f7"]}]
    assert classify(board, chess.Move.from_uci("h4g5"), before, after, lines)[0] == "Brilliant"


def test_positive_coach_fallback_separates_actual_and_suggested_replies():
    from types import SimpleNamespace
    from ml.coaching.study import fallback_steps
    after = chess.Board()
    after.push_uci("e2e4")
    move = SimpleNamespace(fen_before=chess.STARTING_FEN, fen_after=after.fen(),
                           uci="e2e4", san="e4", label="Great", move_number=1)
    actual = chess.Move.from_uci("e7e5")
    following = SimpleNamespace(fen_before=move.fen_after, uci=actual.uci(), colour="black", move_number=1)
    steps = fallback_steps(move, {"san": ["c5"], "uci": ["c7c5"]},
                           {"san": ["e4", "e5", "Nf3"], "uci": ["e2e4", "e7e5", "g1f3"]})
    assert "actually replied" not in steps[0]["body"]
    assert "e5" not in steps[0]["body"]
    assert "suggested future continuation starts c5" in steps[0]["body"]
    assert steps[0]["title"].startswith("Why this great")


def test_coach_line_capture_facts_block_false_material_claims():
    from ml.coaching.evidence import capture_facts
    fen = "rnb2rk1/pp2qp2/2p1pn1p/4N1p1/2BP3B/2Q3R1/PPP2P1P/2KR4 w - - 0 17"
    facts = capture_facts(fen, ["h4g5", "h6g5", "g3g5", "g8h8"])
    assert facts["white_captures"] == ["pawn", "pawn"]
    assert facts["black_captures"] == ["bishop"]
    assert facts["checks"] == [{"colour": "white", "move": "Rxg5+"}]


def test_reanalysis_overwrites_single_review(client, review_coach_model):
    pgn = '[White "White"]\n[Black "Black"]\n[Result "*"]\n\n1. e4 e5 2. Nf3 Nc6 *'
    game = client.post("/api/library/games/import-pgn", json={"pgn": pgn, "colour": "white"}).json()
    url = "/api/reviews/games/" + str(game["id"])
    first = client.post(url, json={"mode": "quick"})
    assert first.status_code == 202
    run = client.get("/api/reviews/" + str(first.json()["id"])).json()
    assert run["status"] == "complete", run["error"]
    assert len(run["moves"]) == 4
    assert run["moves"][0]["label"] == "Book"
    assert run["moves"][0]["fen_after"] == run["moves"][1]["fen_before"]
    second = client.post(url, json={"mode": "quick"}).json()
    assert second["id"] == first.json()["id"]
    assert len(client.get(url).json()) == 1
    refreshed = client.get("/api/reviews/" + str(second["id"])).json()
    assert refreshed["status"] == "complete"
    assert len(refreshed["moves"]) == 4


def test_board_analysis_is_temporary(client):
    response = client.post("/api/chess/position", json={"fen": chess.STARTING_FEN})
    assert response.status_code == 200
    assert client.get("/api/library/games").json()["total"] == 0


def test_future_bot_games_share_library(client):
    from app.database import get_db
    from app.main import app
    from app.models import Game, utcnow
    generator = app.dependency_overrides[get_db]()
    db = next(generator)
    try:
        db.add(Game(source_key="bot-test", source="bot", url=None, pgn="1. e4 e5 *",
                    played_at=utcnow(), white="Owner", black="Bot", white_result="draw",
                    black_result="draw", time_control="600", rated=False,
                    owner_colour="white", owner_outcome="draw"))
        db.commit()
    finally:
        generator.close()
    result = client.get("/api/library/games", params={"source": "bot", "colour": "white"}).json()
    assert result["total"] == 1
    assert result["games"][0]["source"] == "bot"
    assert result["games"][0]["account_id"] is None
    assert result["games"][0]["outcome"] == "draw"

def test_tricky_fork_heuristic():
    import chess
    from app.classification import tactical_threat, tricky
    board = chess.Board("4k3/2q1r3/8/8/8/2N5/8/K7 w - - 0 1")
    move = chess.Move.from_uci("c3d5")
    assert move in board.legal_moves
    assert tactical_threat(board, move) == "fork"
    assert tricky(board, move, [{"uci": ["a1b1"]}])


def test_defended_pawn_fork_is_not_a_brilliant_sacrifice():
    from app.classification import genuine_offer, tactical_offer
    board = chess.Board("r1bqkbnr/pppp1pp1/7p/1B1N4/3pP3/8/PPPP1PPP/R1BQK2R b KQkq - 1 6")
    move = chess.Move.from_uci("c7c6")
    before = score_data(chess.engine.PovScore(chess.engine.Cp(-275), chess.WHITE))
    after = score_data(chess.engine.PovScore(chess.engine.Cp(-288), chess.WHITE))
    second = score_data(chess.engine.PovScore(chess.engine.Cp(-144), chess.WHITE))
    lines = [{**before, "uci": ["c7c6", "e1g1", "c6d5", "e4d5"]},
             {**second, "uci": ["g7g5"]}]
    assert not genuine_offer(board, move)
    assert not tactical_offer(board, move, lines[0])
    assert classify(board, move, before, after, lines)[0] == "Best"

def test_coaching_progress_counts_saved_moves(client):
    from app.database import get_db
    from app.main import app
    from app.reviews import coaching_progress
    from app.study_models import CoachPosition
    from app.models import AnalyzedMove
    session = app.dependency_overrides[get_db]()
    db = next(session)
    try:
        for ply, model in enumerate(("board-rules", "verified-line", "local-model"), 1):
            db.add(AnalyzedMove(analysis_id=42, ply=ply, fen_before="", fen_after="", san="e4",
                uci="e2e4", colour="white", move_number=1, before_score={}, after_score={},
                lines=[], label="Good", cp_loss=0, forced=False))
            db.add(CoachPosition(analysis_id=42, ply=ply, steps=[], model=model))
        db.commit()
        assert coaching_progress(db, 42) == {"completed": 1, "total": 3}
        db.get(CoachPosition, (42, 1)).model = "local-model"
        db.commit()
        assert coaching_progress(db, 42) == {"completed": 2, "total": 3}
    finally:
        session.close()


def test_coach_only_covers_standout_issues_and_good():
    from ml.coaching.study import COACHED_LABELS
    assert COACHED_LABELS == {"brilliant", "great", "tricky", "good", "inaccuracy", "mistake", "miss", "blunder"}
    assert not COACHED_LABELS.intersection({"book", "excellent", "best"})


def test_cancel_running_review_removes_analysis_data(client, review_coach_model):
    from app import reviews, review_progress
    from app.database import get_db
    from app.main import app
    from app.models import GameAnalysis, AnalyzedMove
    from sqlalchemy import select
    pgn = '[White "White"]\n[Black "Black"]\n[Result "*"]\n\n1. e4 e5 *'
    game = client.post("/api/library/games/import-pgn", json={"pgn": pgn, "colour": "white"}).json()
    run = client.post("/api/reviews/games/" + str(game["id"]), json={"mode": "quick"}).json()
    gen = app.dependency_overrides[get_db]()
    db = next(gen)
    try:
        row = db.get(GameAnalysis, run["id"])
        row.status = "running"
        db.commit()
        assert reviews.review_lock.acquire(blocking=False)
        token = review_progress.register_cancel(row.id)
        response = client.post("/api/reviews/" + str(row.id) + "/cancel")
        assert response.status_code == 202 and token.event.is_set()
        reviews.finish_review_job(row.id, db.get_bind())
        db.expire_all()
        assert db.get(GameAnalysis, row.id).status == "cancelled"
        assert not db.scalar(select(AnalyzedMove.ply).where(AnalyzedMove.analysis_id == row.id))
        assert client.post("/api/reviews/" + str(row.id) + "/cancel").status_code == 409
    finally:
        gen.close()
