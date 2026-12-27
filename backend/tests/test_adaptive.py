import chess

from ml.coaching import adaptive
from ml.curriculum.progress import upgrade


def score(value, mate=None):
    return {"numeric": value, "mate": mate, "white_probability": 1 / (1 + __import__("math").exp(-value / 250))}


def test_adaptive_baseline_and_critical_recheck():
    board = chess.Board()
    move = board.parse_san("f3")
    before, after = score(30), score(-180)
    lines = [{"uci": ["e2e4"], "numeric": 30, "depth": 10}]
    settings = {"mode": "standard", "seconds": .8, "depth": 20, "multipv": 3}
    assert adaptive.baseline(settings)["depth"] == 20
    assert adaptive.baseline(settings)["seconds"] is None
    calls = []
    def evaluate(engine, position, limits, run):
        calls.append(limits)
        return score(20), [{"uci": ["e2e4"], "numeric": 20, "depth": 19}]
    result, cost = adaptive.refine(None, evaluate, board, move, before, after, lines, settings, 1, 3)
    assert result and result[0]["adaptive"]["reason"] == "evaluation change"
    assert cost == 1.8 and len(calls) == 2
    assert board.fen() == chess.STARTING_FEN
    assert adaptive.refine(None, evaluate, board, move, before, after, lines, settings, 1, 0) == (None, 0)


def test_shallow_recheck_does_not_replace_baseline():
    board = chess.Board()
    move = board.parse_san("f3")
    lines = [{"uci": ["e2e4"], "numeric": 30, "depth": 15}]
    def evaluate(*args):
        return score(20), [{"uci": ["e2e4"], "numeric": 20, "depth": 14}]
    result, _ = adaptive.refine(None, evaluate, board, move, score(30), score(-180), lines,
                                {"mode": "quick", "multipv": 3}, 1, 2)
    assert result is None


def test_legacy_course_progress_is_preserved():
    old = {"stage": 2, "stages": {"0": {"done": True}, "1": {"done": True, "cursor": 3},
                                  "2": {"done": False, "path": ["e2e4"]}}}
    new = upgrade(old)
    assert new["stage"] == 6 and new["stages"]["5"]["cursor"] == 3
    assert new["stages"]["6"]["path"] == ["e2e4"]
    assert all(new["stages"][str(i)]["done"] for i in range(5))
    assert upgrade(new) == new


def test_legacy_endgame_paths_keep_their_starting_position():
    from ml.endgames.course import BY_ID, board_for
    course = BY_ID["queen-mate"]
    board = chess.Board(course[3][1])
    move = next(iter(board.legal_moves))
    board.push(move)
    migrated = upgrade({"stage": 3, "stages": {"3": {"path": [move.uci()], "unit": 0}}},
                       endgame=True)
    state = {"path": [], "unit": 0, **migrated["stages"]["7"]}
    restored, _ = board_for(course, 7, state)
    assert restored.fen() == board.fen()


def test_deep_verification_uses_depth_not_time(monkeypatch):
    from ml.coaching import adaptive
    board = chess.Board()
    move = chess.Move.from_uci("e2e4")
    before = {"numeric": 30, "white_probability": .53}
    after = {"numeric": -90, "white_probability": .41}
    lines = [{"uci": ["d2d4"], "depth": 23, **before}]
    calls = []
    def evaluate(engine, position, limits, run):
        calls.append(limits)
        score = {"numeric": 30, "white_probability": .53}
        return score, [{"uci": ["d2d4"], "depth": limits["depth"], **score}]
    result, cost = adaptive.refine(None, evaluate, board, move, before, after, lines,
                                   {"mode": "deep", "multipv": 3}, 1, 0)
    assert result is not None and cost == 8
    assert all(c["seconds"] == 4 and c["depth"] == 28 for c in calls)
    assert adaptive.baseline({"mode": "deep"})["depth"] == 23


def test_every_review_preset_has_a_depth_floor_without_a_time_cap():
    for mode, depth in [("quick", 18), ("standard", 20), ("deep", 23)]:
        limits = adaptive.baseline({"mode": mode, "seconds": .01, "depth": 5})
        assert limits["depth"] == depth >= adaptive.MIN_REVIEW_DEPTH
        assert limits["seconds"] is None


def test_selected_review_depth_is_the_baseline():
    assert adaptive.baseline({"mode": "deep", "requested_depth": 18})["depth"] == 18
    assert adaptive.baseline({"mode": "deep", "requested_depth": 30})["depth"] == 30
    assert adaptive.baseline({"mode": "deep", "requested_depth": 18})["seconds"] is None
