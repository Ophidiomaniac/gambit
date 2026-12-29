from app.classification import accurate_label, accuracy_percent


def test_accuracy_counts_only_qualifying_classes():
    assert all(accurate_label(x) for x in ("Book", "Excellent", "Best", "Great", "Brilliant", "Tricky"))
    assert not any(accurate_label(x) for x in ("Good", "Inaccuracy", "Mistake", "Miss", "Blunder"))
    assert accuracy_percent(["Best", "Good", "Book", "Blunder"]) == 50.0
    assert accuracy_percent([]) is None
