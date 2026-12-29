from app.classification import accurate_label, accuracy_percent, accuracy_from_counts, label_credit


def test_accuracy_counts_only_qualifying_classes():
    assert all(accurate_label(x) for x in ("Book", "Excellent", "Best", "Great", "Brilliant", "Tricky"))
    assert not any(accurate_label(x) for x in ("Good", "Inaccuracy", "Mistake", "Miss", "Blunder"))
    assert accuracy_percent(["Best", "Good", "Book", "Blunder"]) == 62.5
    assert accuracy_percent([]) is None

def test_good_receives_half_credit():
    assert label_credit("Good") == 0.5
    assert accuracy_percent(["Best", "Good", "Book", "Blunder"]) == 62.5
    assert accuracy_from_counts({"Good": 2, "Best": 1, "Blunder": 1}) == 50.0
