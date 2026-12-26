from datetime import datetime, timedelta

from app.database import get_db
from app.main import app
from app.models import AccountGame, ChessAccount, Game
from app.library_metrics import pgn_metrics


def test_full_move_count_and_recorded_rating_change():
    pgn = '[WhiteRatingDiff "+12"]\n[BlackRatingDiff "-12"]\n\n1. e4 e5 2. Nf3 *'
    assert pgn_metrics(pgn) == (2, 12, -12)
    assert pgn_metrics("1. e4 e5 2. Nf3 Nc6 *") == (2, None, None)


def test_library_changes_are_account_relative_and_newest_first(client):
    db = next(app.dependency_overrides[get_db]())
    account = ChessAccount(username="owner")
    db.add(account)
    db.flush()
    for i, rating in enumerate((1200, 1211)):
        game = Game(source_key=f"game-{i}", source="chesscom", pgn="1. e4 e5 2. Nf3 *",
                    played_at=datetime(2025, 1, 1) + timedelta(days=i), white="Opponent", black="Owner",
                    white_rating=1300, black_rating=rating, white_result="loss", black_result="win",
                    time_control="600", rated=True)
        db.add(game)
        db.flush()
        db.add(AccountGame(account_id=account.id, game_id=game.id, colour="black", outcome="win"))
    db.commit()
    games = client.get("/api/library/games").json()["games"]
    assert games[0]["rating_delta"] == 11
    assert games[0]["full_moves"] == 2 and games[0]["colour"] == "black"
    assert games[1]["rating_delta"] is None
