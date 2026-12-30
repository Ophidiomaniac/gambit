import chess
from types import SimpleNamespace
from ml.coaching import board_lesson


def test_ordinary_lines_stop_after_two_full_moves(monkeypatch):
    monkeypatch.setattr(board_lesson, "opponent_top_moves", lambda _: frozenset())
    row = SimpleNamespace(label="Inaccuracy", fen_before=chess.STARTING_FEN, uci="e2e4",
        after_lines=[{"cp": 0, "uci": ["e7e5", "g1f3", "b8c6", "f1b5", "a7a6", "b5a4", "g8f6"]}],
        lines=[{"cp": 0, "uci": ["d2d4", "d7d5", "c2c4", "e7e6", "b1c3", "g8f6"]}])
    human = [("a high-rated player", ["g1f3", "d7d5", "d2d4", "g8f6", "c2c4"]),
             ("a player near your rating", ["c2c4", "e7e5", "b1c3", "g8f6", "g2g3"])]
    steps = board_lesson.build_lesson(row, human)
    for heading in ("Move analysis", "Alternate line 1", "Grand master line", "Your ELO line"):
        line = [s for s in steps if s.get("heading") == heading and s["type"] == "move"]
        assert len(line) == 4
        assert max(len(s["frames"]) for s in line) == 4


def test_mate_is_one_step_even_for_non_issue_moves():
    board = chess.Board("8/8/8/8/8/5k2/P4q2/7K w - - 0 1")
    row = SimpleNamespace(label="Good", fen_before=board.fen(), uci="a2a3",
                          after_lines=[{"mate": -1, "uci": ["f2g2"]}], lines=[])
    steps = board_lesson.build_lesson(row)
    moves = [s for s in steps if s["type"] == "move"]
    assert len(moves) == 1
    plans = [p["mate_plan"] for p in moves[0]["parts"] if "mate_plan" in p]
    assert len(plans) == 1 and plans[0]["frames"][-1]["san"] == "Qg2#"
    after = board.copy()
    after.push_uci("a2a3")
    assert board_lesson.short_mate_plan(after, ["f2g2"], -6) is not None
    assert board_lesson.short_mate_plan(after, ["f2g2"], -7) is None
