import chess
from ml.learning.exchange_data import MODULES
from ml.learning.exchange_workshop import positions, STAGES
from ml.openings.course import BY_ID
from ml.openings.details import DETAILS
from ml.curriculum.notes import OPENINGS


def test_workshop_lines_are_legal():
    assert len(STAGES) == 24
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
    assert first["stage"] == 0 and len(first["stages"]) == 24
    practice = client.post(endpoint, json={"action": "open", "stage": 2}).json()
    assert practice["hint"] and len(practice["line"]) == 1
    root = chess.Board(practice["fen"])
    target = positions(MODULES[0][1][2][1], MODULES[0][1][2][2])[1]["uci"]
    other = next(m.uci() for m in root.legal_moves if m.uci() != target)
    wrong = client.post(endpoint, json={"action": "move", "stage": 2, "move": other}).json()
    assert wrong["wrong"] and not wrong["answered"]
    solved = client.post(endpoint, json={"action": "move", "stage": 2, "move": target}).json()
    assert solved["answered"] and 2 in solved["completed"]
    challenge = client.post(endpoint, json={"action": "open", "stage": 3}).json()
    assert challenge["hint"] is None
    again = client.post(endpoint, json={"action": "open", "stage": 2}).json()
    assert again["answered"]
