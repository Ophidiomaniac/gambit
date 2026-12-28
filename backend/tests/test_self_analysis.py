import chess

from ml.learning.self_analysis import CHALLENGE_START, LABELS, STAGES, stage_case, study_lines
from ml.learning.self_analysis_data import MODULES
from ml.learning.self_analysis_lines import LINES
from ml.learning.self_analysis_notes import COMPARISONS
from ml.learning.self_analysis_theory import THEORY


def test_self_analysis_reference_positions():
    assert len(MODULES) == len(THEORY) == 6
    assert len(STAGES) == 24 and len(LINES) == 18
    assert set(COMPARISONS) == set(LINES)
    assert [stage_case(i)[1] for i in range(24)] == ["theory"] * 6 + ["worked"] * 12 + ["challenge"] * 6
    for _, cases in MODULES:
        for case in cases:
            fen, assessment, _, _ = LINES[case[0]]
            assert chess.Board(fen).is_valid() and assessment in LABELS
            for line in study_lines(case):
                board = chess.Board(fen)
                assert len(line) > 1
                for frame in line[1:]:
                    board.push_uci(frame["uci"])
                    assert board.fen() == frame["fen"]


def test_self_analysis_reflection_is_saved_before_reference(client):
    endpoint = "/api/learning/self-analysis-masterclass/session"
    first = client.post(endpoint, json={"action": "open"}).json()
    assert first["mode"] == "theory" and len(first["steps"]) == 4
    challenge = client.post(endpoint, json={"action": "open", "stage": CHALLENGE_START}).json()
    assert challenge["steps"] == [] and challenge["reference_label"] is None
    invalid = client.post(endpoint, json={"action": "reflect", "stage": CHALLENGE_START})
    assert invalid.status_code == 422
    notes = {"assessment": "equal", "candidate": "Improve development", "reasoning": "Both kings are safe."}
    saved = client.post(endpoint, json={"action": "reflect", "stage": CHALLENGE_START, "reflection": notes}).json()
    assert saved["answered"] and saved["reflection"] == notes and saved["reference_label"]
    assert len(saved["steps"]) == 4 and CHALLENGE_START in saved["completed"]
    reopened = client.post(endpoint, json={"action": "open", "stage": CHALLENGE_START}).json()
    assert reopened["reflection"] == notes
    edited = client.post(endpoint, json={"action": "reset", "stage": CHALLENGE_START}).json()
    assert not edited["answered"] and not edited["steps"] and edited["reflection"] == notes
    catalog = client.get("/api/learning?category=calculation").json()
    lesson = next(item for item in catalog if item["id"] == "self-analysis-masterclass")
    assert lesson["stage_total"] == 24 and CHALLENGE_START in lesson["completed"]
