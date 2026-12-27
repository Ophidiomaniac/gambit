import chess
from ml.learning.exchange_data import MODULES
from ml.learning.exchange_workshop import positions, STAGES, stage_case, upgrade_workshop, CHALLENGE_START
from ml.openings.course import BY_ID
from ml.openings.details import DETAILS
from ml.curriculum.notes import OPENINGS


def test_workshop_lines_are_legal():
    assert len(STAGES) == 30
    assert [stage_case(i)[1] for i in range(30)] == ["theory"] * 6 + ["worked"] * 18 + ["challenge"] * 6
    for _, cases in MODULES:
        assert len(cases) == 4
        for _, setup, main, alternative, *_ in cases:
            for line in (main, alternative):
                replay = positions(setup, line)
                assert len(replay) > 1
                assert chess.Board(replay[-1]["fen"]).is_valid()


def test_reti_course_and_branches_are_legal():
    lesson = BY_ID["reti"]
    assert "reti" in OPENINGS
    for line in lesson.lines + DETAILS["reti"][3] + DETAILS["reti"][4]:
        board = chess.Board()
        for san in line.split():
            board.push_san(san)


def test_workshop_progress_and_practice(client, monkeypatch):
    from ml.curriculum import verify
    monkeypatch.setattr(verify, "schedule", lambda *args, **kwargs: None)
    endpoint = "/api/learning/exchange-workshop/session"
    first = client.post(endpoint, json={"action": "open"}).json()
    assert first["stage"] == 0 and len(first["stages"]) == 30
    assert first["mode"] == "theory" and len(first["steps"]) == 4
    worked = client.post(endpoint, json={"action": "open", "stage": 6}).json()
    assert worked["mode"] == "worked" and len(worked["steps"]) == 4
    assert worked["steps"][1]["line"][1]["uci"]
    assert worked["steps"][2]["line"][1]["uci"]
    completed = client.post(endpoint, json={"action": "next", "stage": 6}).json()
    assert 6 in completed["completed"] and completed["stage"] == 7
    challenge = client.post(endpoint, json={"action": "open", "stage": CHALLENGE_START}).json()
    assert challenge["mode"] == "challenge" and challenge["steps"] == []
    root = chess.Board(challenge["fen"])
    target = positions(MODULES[0][1][3][1], MODULES[0][1][3][2])[1]["uci"]
    other = next(m.uci() for m in root.legal_moves if m.uci() != target)
    wrong = client.post(endpoint, json={"action": "move", "stage": CHALLENGE_START, "move": other}).json()
    assert wrong["wrong"] and not wrong["answered"]
    solved = client.post(endpoint, json={"action": "move", "stage": CHALLENGE_START, "move": target}).json()
    assert solved["answered"] and CHALLENGE_START in solved["completed"] and solved["steps"]


def test_old_workshop_progress_is_preserved():
    old = {"curriculum_version": 2, "stage": 3, "stages": {
        "0": {"done": True}, "2": {"done": True}, "3": {"done": True}}}
    updated = upgrade_workshop(old)
    assert updated["stage"] == 24
    assert set(updated["stages"]) == {"6", "8", "24"}
    assert upgrade_workshop(updated) == updated
