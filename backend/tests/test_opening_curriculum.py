import chess
from dataclasses import replace

from ml.openings.course import COURSE, graph
from ml.openings.details import DETAILS
from ml.openings.curriculum import units, board_at, IDENTITY_PLIES, moves_for


def test_every_course_has_legal_varied_drills():
    for lesson in COURSE:
        detail = DETAILS[lesson.id]
        graph(replace(lesson, lines=lesson.lines + detail[3] + detail[4]))
        assert lesson.id in IDENTITY_PLIES
        for stage in (2, 3, 4, 5, 6, 8):
            exercises = units(lesson, stage)
            assert exercises, (lesson.id, stage)
            for exercise in exercises:
                board = board_at(exercise["line"][:exercise["start"]])
                if exercise.get("single"):
                    assert board.turn == (lesson.colour == "white")
                assert chess.Move.from_uci(exercise["line"][exercise["start"]]) in board.legal_moves
        # Challenge positions must be absent from all guided lines.
        known = set()
        for line in lesson.lines + detail[3]:
            board = chess.Board()
            for move in moves_for(line):
                known.add(" ".join(board.fen().split()[:4]))
                board.push_uci(move)
        for exercise in units(lesson, 8):
            board = board_at(exercise["line"][:exercise["start"]])
            assert " ".join(board.fen().split()[:4]) not in known


def test_course_navigation_persists_and_coach_guides(client):
    endpoint = "/api/openings/scotch/session"
    state = client.post(endpoint, json={"action": "open"}).json()
    assert state["stage"] == 0 and state["reading"]
    state = client.post(endpoint, json={"action": "next", "stage": 0}).json()
    assert state["stage"] == 1 and 0 in state["completed"]
    state = client.post(endpoint, json={"action": "next", "stage": 1}).json()
    assert state["stage"] == 2 and "Next, play" in state["coach"]
    assert client.post(endpoint, json={"action": "next", "stage": 2}).status_code == 422
    lesson = next(l for l in COURSE if l.id == "scotch")
    for stage in (2, 3, 4, 5, 6, 8):
        state = client.post(endpoint, json={"action": "open", "stage": stage}).json()
        if stage == 8:
            assert state["hint"] is None
        while not state["done"]:
            exercise = units(lesson, stage)[state["unit"]]
            expected = exercise["line"][len(state["history"])]
            response = client.post(endpoint, json={"action": "move", "stage": stage, "move": expected})
            assert response.status_code == 200, response.text
            state = response.json()
        assert stage in state["completed"]
    state = client.post(endpoint, json={"action": "open"}).json()
    assert state["stage"] == 8 and state["done"]
    catalog = client.get("/api/openings").json()
    assert next(l for l in catalog if l["id"] == "scotch")["started"]


def test_final_game_undo_and_rating_matched_opponent(client, monkeypatch):
    from ml.openings import curriculum
    calls = []
    monkeypatch.setattr(curriculum, "explain_error", lambda *args: "Coach explains the alternative.")
    def predict(fen, self_elo, opponent_elo, **kwargs):
        calls.append((self_elo, opponent_elo, kwargs))
        board = chess.Board(fen)
        return {"moves": [{"uci": next(iter(board.legal_moves)).uci()}]}
    monkeypatch.setattr(curriculum.maia, "predict", predict)
    endpoint = "/api/openings/scotch/session"
    state = client.post(endpoint, json={"action": "open", "stage": 9}).json()
    bad = client.post(endpoint, json={"action": "move", "stage": 9, "move": "a2a3"}).json()
    assert bad["pending"] and bad["wrong"] and "Coach" in bad["coach"]
    state = client.post(endpoint, json={"action": "undo", "stage": 9}).json()
    assert not state["pending"] and not state["history"]
    for move in ("e2e4", "g1f3", "d2d4"):
        response = client.post(endpoint, json={"action": "move", "stage": 9, "move": move})
        assert response.status_code == 200, response.text
    assert calls and calls[-1][0] == calls[-1][1] and calls[-1][2]["sample"]
    state = client.post(endpoint, json={"action": "undo", "stage": 9}).json()
    assert len(state["history"]) == 4
