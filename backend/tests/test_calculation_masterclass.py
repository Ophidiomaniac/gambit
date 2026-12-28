import chess

from ml.learning.calculation_masterclass import (
    CHALLENGE_START, STAGES, stage_case, study_lines,
)
from ml.learning.calculation_masterclass_data import MODULES
from ml.learning.calculation_masterclass_lines import LINES
from ml.learning.calculation_masterclass_theory import THEORY


def test_masterclass_positions_and_structure():
    assert len(MODULES) == len(THEORY) == 6
    assert len(STAGES) == 30
    assert [stage_case(i)[1] for i in range(30)] == ["theory"] * 6 + ["worked"] * 18 + ["challenge"] * 6
    assert len(LINES) == 24
    for _, cases in MODULES:
        assert len(cases) == 4
        for case in cases:
            main, alternative = study_lines(case)
            root = chess.Board(main[0]["fen"])
            assert root.is_valid()
            assert main[1]["san"] == case[2]
            assert alternative[1]["san"] == case[3]
            for line in (main, alternative):
                board = root.copy()
                for frame in line[1:]:
                    board.push_uci(frame["uci"])
                    assert board.fen() == frame["fen"]


def test_masterclass_session_and_challenge(client, monkeypatch):
    from ml.curriculum import verify
    monkeypatch.setattr(verify, "schedule", lambda *args, **kwargs: None)
    endpoint = "/api/learning/strong-moves-masterclass/session"
    first = client.post(endpoint, json={"action": "open"}).json()
    assert first["mode"] == "theory" and len(first["steps"]) == 4
    worked = client.post(endpoint, json={"action": "open", "stage": 6}).json()
    assert worked["mode"] == "worked" and worked["steps"][1]["line"][1]["uci"]
    advanced = client.post(endpoint, json={"action": "next", "stage": 6}).json()
    assert 6 in advanced["completed"] and advanced["stage"] == 7
    challenge = client.post(endpoint, json={"action": "open", "stage": CHALLENGE_START}).json()
    assert challenge["mode"] == "challenge" and challenge["steps"] == []
    _, _, case = stage_case(CHALLENGE_START)
    main, _ = study_lines(case)
    board = chess.Board(challenge["fen"])
    target = main[1]["uci"]
    other = next(m.uci() for m in board.legal_moves if m.uci() != target)
    wrong = client.post(endpoint, json={"action": "move", "stage": CHALLENGE_START, "move": other}).json()
    assert wrong["wrong"] and not wrong["answered"] and not wrong["steps"]
    solved = client.post(endpoint, json={"action": "move", "stage": CHALLENGE_START, "move": target}).json()
    assert solved["answered"] and CHALLENGE_START in solved["completed"] and solved["steps"]
    catalog = client.get("/api/learning?category=calculation").json()
    lesson = next(item for item in catalog if item["id"] == "strong-moves-masterclass")
    assert lesson["stage_total"] == 30 and CHALLENGE_START in lesson["completed"]
