import chess
from ml.openings.course import COURSE, advance, graph


def test_all_course_lines_are_legal_and_reachable():
    for lesson in COURSE:
        graph(lesson)
        state = advance(lesson, [])
        while not state["complete"]:
            board = chess.Board(state["fen"])
            move = board.parse_san(state["hint"]).uci()
            state = advance(lesson, state["path"], move)
            assert state["feedback"] == "Correct."
        assert state["path"]


def test_opening_challenge_and_completion_are_persistent(client):
    catalog = client.get("/api/openings").json()
    assert len(catalog) == len(COURSE)
    state = client.post("/api/openings/italian", json={"mode": "challenge"}).json()
    assert state["hint"] is None
    wrong = client.post("/api/openings/italian", json={"mode": "challenge", "path": [], "move": "a2a3"})
    assert wrong.json()["path"] == []
    lesson = next(l for l in COURSE if l.id == "italian")
    guided = advance(lesson, [])
    while not guided["complete"]:
        move = chess.Board(guided["fen"]).parse_san(guided["hint"]).uci()
        response = client.post("/api/openings/italian", json={
            "mode": "challenge", "path": guided["path"], "move": move})
        assert response.status_code == 200
        guided = advance(lesson, guided["path"], move)
    item = next(l for l in client.get("/api/openings").json() if l["id"] == "italian")
    assert item["challenge_done"] and not item["lesson_done"]
    assert client.get("/api/coach/progress").json()["training_progress"]["opening_challenges"] == 1
    assert client.post("/api/openings/italian", json={"mode": "lesson", "path": ["e2e5"]}).status_code == 422


def test_transposed_london_move_order_is_accepted():
    lesson = next(l for l in COURSE if l.id == "london")
    state = advance(lesson, [], "d2d4")
    state = advance(lesson, state["path"], "g1f3")
    assert state["feedback"] == "Correct."
