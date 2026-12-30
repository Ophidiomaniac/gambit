from app.review_progress import ReviewProgress, start, get, remove


def test_progress_updates_independently():
    p = start(123)
    try:
        p.scan(3)
        p.depth(20)
        p.classify()
        p.queue_coach()
        assert get(123) == {"scanned": 3, "search_depth": 20, "moves_verified": 1, "moves_classified": 1, "coach_queued": 1, "coach_inferred": 0, "coach_finished": 0, "insights_queued": 0, "insights_finished": 0}
        p.scan(7)
        p.queue_coach()
        p.queue_insight()
        p.finish_insight()
        p.finish_coach()
        p.scan(5)
        assert get(123) == {"scanned": 7, "search_depth": 20, "moves_verified": 1, "moves_classified": 1, "coach_queued": 2, "coach_inferred": 0, "coach_finished": 1, "insights_queued": 1, "insights_finished": 1}
    finally:
        remove(123)
    assert get(123) is None
