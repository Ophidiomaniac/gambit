from types import SimpleNamespace

from app.review_state import engine_ready


def test_engine_ready_only_after_classifications_are_saved():
    def run(status, phase, completed, total):
        return SimpleNamespace(status=status, settings={"phase": phase}, completed=completed, total=total)

    assert not engine_ready(run("pending", "engine", 4, 4))
    assert not engine_ready(run("running", "engine", 4, 4))
    assert not engine_ready(run("running", "coaching", 3, 4))
    assert engine_ready(run("running", "coaching", 4, 4))
    assert engine_ready(run("coach_failed", "coaching", 4, 4))
    assert engine_ready(run("complete", "complete", 4, 4))
