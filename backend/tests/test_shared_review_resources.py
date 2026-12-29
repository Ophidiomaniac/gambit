import threading
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

import chess

from app import review_progress
from app import review_engines


def test_review_claims_and_cancellation_are_independent():
    a = review_progress.try_register_cancel(91001)
    b = review_progress.try_register_cancel(91002)
    try:
        assert a and b and review_progress.try_register_cancel(91001) is None
        assert review_progress.request_cancel(91001)
        assert a.event.is_set() and not b.event.is_set()
    finally:
        review_progress.finish_cancel(91001)
        review_progress.finish_cancel(91002)


def test_concurrent_reviews_share_engine_capacity(monkeypatch):
    class Engine:
        id = {"name": "Test"}
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def configure(self, options): pass
    monkeypatch.setattr(review_engines.chess.engine.SimpleEngine, "popen_uci", lambda *a, **k: Engine())
    monkeypatch.setattr(review_engines.syzygy, "engine_options", lambda *a: {})
    barrier = threading.Barrier(2, timeout=3)
    lock = threading.Lock()
    state = {"active": 0, "peak": 0}
    def job():
        with review_engines.shared_engines(2, 1) as pool:
            with pool.lease(False, None, chess.Board()):
                with lock:
                    state["active"] += 1
                    state["peak"] = max(state["peak"], state["active"])
                barrier.wait()
                with lock:
                    state["active"] -= 1
                return id(pool)
    with ThreadPoolExecutor(2) as workers:
        futures = [workers.submit(job) for _ in range(2)]
        assert len({f.result() for f in futures}) == 1
    assert state["peak"] == 2


def test_notifications_are_incremental():
    cursor = review_progress.notifications()["cursor"]
    review_progress.notify_complete(91003, "Opponent")
    events = review_progress.notifications(cursor)["events"]
    assert events[-1]["analysis_id"] == 91003
    assert events[-1]["opponent"] == "Opponent"


def test_multiple_games_can_start_and_same_game_is_rejected(client, monkeypatch):
    from app import reviews
    monkeypatch.setattr(reviews, "run_review", lambda *args: None)
    ids = []
    try:
        for white, opening in (("First", "e4"), ("Second", "d4")):
            pgn = f'[White "{white}"]\n[Black "Opponent"]\n[Result "*"]\n\n1. {opening} *'
            game = client.post("/api/library/games/import-pgn", json={"pgn": pgn, "colour": "white"}).json()
            ids.append(game["id"])
            response = client.post(f"/api/reviews/games/{game['id']}", json={"mode": "quick"})
            assert response.status_code == 202
        assert client.post(f"/api/reviews/games/{ids[0]}", json={"mode": "quick"}).status_code == 409
        statuses = client.get("/api/reviews/statuses?ids=" + ",".join(map(str, ids))).json()
        assert all(statuses[str(i)]["status"] == "pending" for i in ids)
        assert not any(statuses[str(i)]["ready"] for i in ids)
    finally:
        from app.database import get_db
        from app.main import app
        gen = app.dependency_overrides[get_db]()
        db = next(gen)
        try:
            from app.models import GameAnalysis
            from sqlalchemy import select
            for run_id in db.scalars(select(GameAnalysis.id).where(GameAnalysis.game_id.in_(ids))):
                review_progress.finish_cancel(run_id)
        finally:
            gen.close()
