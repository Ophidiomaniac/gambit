from app.classification import move_accuracy


def test_move_accuracy_uses_mover_perspective():
    before = {"white_probability": .7}
    after = {"white_probability": .6}
    assert move_accuracy(before, after, True) == 90.0
    assert move_accuracy(before, after, False) == 100.0
    assert move_accuracy(after, before, False) == 90.0
    assert move_accuracy(before, after, True, best=True) == 100.0


def test_missing_scores_do_not_invent_accuracy():
    assert move_accuracy({}, {}, True) is None
    assert move_accuracy(None, {}, False, forced=True) is None
