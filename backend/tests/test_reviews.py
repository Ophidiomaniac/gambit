import chess
import chess.engine
from app.classification import classify, score_data


def test_classification_uses_mover_perspective():
    board = chess.Board()
    before = score_data(chess.engine.PovScore(chess.engine.Cp(350), chess.WHITE))
    after = score_data(chess.engine.PovScore(chess.engine.Cp(0), chess.WHITE))
    lines = [{**before, "uci": ["e2e4"]}]
    assert classify(board, chess.Move.from_uci("a2a3"), before, after, lines)[0] == "Miss"
    assert classify(board, chess.Move.from_uci("e2e4"), before, after, lines)[0] == "Book"


def test_reanalysis_overwrites_single_review(client):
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
