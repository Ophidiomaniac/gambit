import chess
import pytest

from ml.learning.catalog import LESSONS, GAMBIT_THEORY
from ml.learning.courses import compiled
from ml.openings.details import DETAILS, GAMBIT_NOTES
from ml.openings.curriculum import moves_for


@pytest.mark.parametrize("lesson", LESSONS, ids=lambda lesson: lesson.id)
def test_all_authored_learning_lines_are_legal(lesson):
    for example in lesson.examples:
        fen, _, moves = compiled(example)
        board = chess.Board(fen)
        for san, uci in zip(example.line.split(), moves):
            board.push_uci(uci)
            if san.endswith("#"):
                assert board.is_checkmate(), (lesson.id, san)
            elif san.endswith("+"):
                assert board.is_check(), (lesson.id, san)


def test_gambit_theory_and_opening_branches():
    assert all(lesson.id in GAMBIT_THEORY for lesson in LESSONS if lesson.category == "gambits")
    for opening in ("scotch", "vienna"):
        assert opening in GAMBIT_NOTES
        for line in DETAILS[opening][3] + DETAILS[opening][4]:
            assert moves_for(line)


def test_counter_gambits_are_catalogued_with_their_own_tracks(client):
    response = client.get("/api/learning", params={"category": "gambits"})
    response.raise_for_status()
    courses = {item["id"]: item for item in response.json()}
    assert courses["deutz-gambit-defence"]["track"] == "counter"
    assert courses["danish-defence"]["track"] == "counter"
    assert courses["danish-gambit"]["track"] == "play"


def test_guided_learning_progress_and_challenge(client):
    lesson = next(lesson for lesson in LESSONS if lesson.id == "kings-gambit")
    endpoint = f"/api/learning/{lesson.id}/session"

    def act(action, stage=None, move=None):
        response = client.post(endpoint, json={"action": action, "stage": stage, "move": move})
        response.raise_for_status()
        return response.json()

    catalog = client.get("/api/learning", params={"category": lesson.category}).json()
    assert lesson.id in {item["id"] for item in catalog}
    assert act("open")["stage"] == 0
    from ml.curriculum.study_layout import active_stages, next_stage
    active = active_stages("concept", lesson.id, 9)
    stage = 0
    while stage < 5:
        state = act("next", stage)
        stage = next_stage("concept", lesson.id, stage + 1, 9)
        assert state["stage"] == stage
    if 5 in active:
        guided = state
        for _ in range(guided["line_length"]):
            guided = act("forward", 5)
        assert guided["done"]
    practice = act("next", 5) if 5 in active else state
    assert practice["hint"] and practice["stage"] == 6
    for move in compiled(lesson.examples[0])[2][::2]:
        practice = act("move", 6, move)
    assert practice["done"]
    challenge = act("next", 6)
    assert challenge["stage"] == 7 and challenge["hint"] is None
    for move in compiled(lesson.examples[1])[2][::2]:
        challenge = act("move", 7, move)
    assert challenge["done"]
    assert act("next", 7)["stage"] == 8
    finished = act("next", 8)
    assert set(finished["completed"]) == set(active)
    assert act("open")["stage"] == 8
    report = client.get("/api/coach/progress").json()
    assert report["training_progress"]["gambits_lessons"] == 1
