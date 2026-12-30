import chess
from types import SimpleNamespace
from ml.coaching import board_insights as insights, review_chat


def mock_engine_line(monkeypatch, board, moves):
    """Specify Stockfish's choices for the positions under test."""
    from ml.coaching import board_lesson
    cursor = board.copy()
    choices = {}
    for uci in moves.split():
        move = chess.Move.from_uci(uci)
        assert move in cursor.legal_moves
        choices[cursor.fen()] = move
        cursor.push(move)
    def best(position):
        if position.fen() in choices:
            return choices[position.fen()]
        return next((m for m in position.legal_moves if not position.is_capture(m)), None)
    monkeypatch.setattr(board_lesson, "best_move", best)


def play(sans):
    b = chess.Board()
    for san in sans.split():
        b.push_san(san)
    return b


def test_fork_and_defense_are_board_derived():
    b = chess.Board("7k/5r2/2q5/8/8/5N2/8/K7 w - - 0 1")
    move = b.parse_san("Ne5")
    steps = insights.move_insights(b, move, [move.uci()])
    fork = next(x for x in steps if x["kind"] == "fork")
    assert {"e5", "c6", "f7"} <= set(fork["squares"])
    assert {a["to"] for a in fork["arrows"]} == {"c6", "f7"}
    assert all(a["kind"] == "attack" for a in fork["arrows"])
    b = play("e4 e5 Nf3")
    move = b.parse_san("Nc6")
    # Nxe5 loses the knight to Nxe5, so the pawn is not meaningfully attacked.
    assert not any(x["kind"] == "defend" for x in insights.move_insights(b, move, []))


def test_discovered_attack_and_legal_exchange():
    b = chess.Board("4k3/4q3/8/8/8/8/4B3/4R1K1 w - - 0 1")
    move = b.parse_san("Bd3")
    steps = insights.move_insights(b, move, [move.uci()])
    discovered = next(x for x in steps if x["kind"] == "discovered")
    assert {"from": "e1", "to": "e7", "kind": "attack"} in discovered["arrows"]
    b.push(move)
    assert insights.exchange_score(b, chess.E1, chess.E7) > 0


def test_exchange_avoids_illegal_capture_and_even_trade():
    b = chess.Board("4k3/8/8/3p4/4P3/8/8/4K3 w - - 0 1")
    assert insights.exchange_score(b, chess.E4, chess.D5) == 100
    b = chess.Board("4k3/8/2p5/3p4/4P3/8/8/4K3 w - - 0 1")
    assert insights.exchange_score(b, chess.E4, chess.D5) == 0
    assert insights.exchange_score(b, chess.E4, chess.E8) is None


def test_mode_and_resolution():
    moves = [SimpleNamespace(ply=1, move_number=1, colour="white", san="e4"),
             SimpleNamespace(ply=2, move_number=1, colour="black", san="e5"),
             SimpleNamespace(ply=3, move_number=2, colour="white", san="Nf3")]
    assert review_chat.resolve(moves, 1, "Why 1...e5?") == 2
    assert review_chat.resolve(moves, 2, "Explain move 1 for black") == 2
    assert review_chat.resolve(moves, 3, "Why this move?") == 3
    b = play("e4 e5")
    m = b.parse_san("Nf3")
    row = SimpleNamespace(label="Blunder", fen_before=b.fen(), uci=m.uci(), lines=[{}], after_lines=[{}])
    assert not insights.use_language_model("board", row)
    assert insights.use_language_model("llm", row)


def test_default_review_uses_no_llm_and_chat_is_on_demand(client, monkeypatch):
    from ml.coaching import coach_chain, review_chat
    def forbidden(*args, **kwargs):
        raise AssertionError("Board review must not call the language model")
    monkeypatch.setattr(coach_chain, "infer", forbidden)
    monkeypatch.setattr(coach_chain, "present", forbidden)
    pgn = '[White "White"]\n[Black "Black"]\n[Result "*"]\n\n1. e4 e5 2. Nf3 Nc6 *'
    game = client.post("/api/library/games/import-pgn", json={"pgn": pgn, "colour": "white"}).json()
    start = client.post("/api/reviews/games/" + str(game["id"]), json={"mode": "quick"})
    assert start.status_code == 202
    run_id = start.json()["id"]
    result = client.get(f"/api/reviews/{run_id}").json()
    assert result["status"] == "complete"
    assert result["settings"]["coach_mode"] == "board"
    data = client.get(f"/api/reviews/{run_id}/insights/3")
    assert data.status_code == 200 and not data.json()["use_llm"]
    assert isinstance(data.json()["steps"], list)
    assert all(m["label"].lower() in {"good","inaccuracy","mistake","miss","blunder","great","brilliant","tricky"}
               or not client.get(f"/api/reviews/{run_id}/insights/{m['ply']}").json()["steps"]
               for m in result["moves"] if m["colour"] == "white")
    explored = client.post(f"/api/reviews/{run_id}/explore/insights",
                           json={"root_ply": 2, "moves": ["g1f3"]})
    assert explored.status_code == 200 and not explored.json()["use_llm"]
    target = client.post(f"/api/reviews/{run_id}/chat/resolve", json={"selected_ply": 3, "question": "Why 2...Nc6?"})
    assert target.json()["ply"] == 4
    captured = {}
    def stream(data):
        captured.update(data)
        yield "Nc6 develops the knight."
    monkeypatch.setattr(review_chat, "stream", stream)
    response = client.post(f"/api/reviews/{run_id}/chat", json={
        "selected_ply": 4, "question": "Why 2...Nc6?", "history": []})
    assert response.status_code == 200 and '"type": "done"' in response.text
    assert captured["focus"]["ply"] == 4
    assert len(captured["game_score"]) == 4


def test_self_board_insights_validate_position(client):
    before = chess.Board()
    move = before.parse_san("e4")
    after = before.copy()
    after.push(move)
    response = client.post("/api/chess/board-insights", json={
        "fen": after.fen(), "previous": before.fen(), "played": move.uci()})
    assert response.status_code == 200
    steps = response.json()["steps"]
    assert len(steps) == 1 and steps[0]["type"] == "move"
    assert steps[0]["frames"][-1]["fen"] == after.fen()
    assert steps[0]["parts"][0]["arrows"][0]["kind"] == "move"
    invalid = client.post("/api/chess/board-insights", json={
        "fen": before.fen(), "previous": before.fen(), "played": move.uci()})
    assert invalid.status_code == 422
    assert client.post("/api/chess/board-insights", json={"fen": before.fen()}).json()["steps"] == []


def test_pinned_influence_uses_bitboard():
    b = chess.Board("k3r3/8/8/8/8/8/4R3/4K3 w - - 0 1")
    assert insights.influence_allowed(b, chess.E2, chess.E3)
    assert not insights.influence_allowed(b, chess.E2, chess.D2)
    insights.move_insights(b, b.parse_san("Re3"), [])


def test_board_lesson_groups_moves_and_rewinds_without_replaying_prefix():
    from ml.coaching.board_lesson import build_lesson, trade_line
    b = chess.Board()
    row = SimpleNamespace(label="Inaccuracy", fen_before=b.fen(), uci="e2e4",
        after_lines=[{"cp": 20, "uci": ["e7e5", "g1f3", "b8c6"]},
                     {"cp": 10, "uci": ["e7e5", "b1c3", "b8c6"]}],
        lines=[{"cp": 30, "uci": ["d2d4", "d7d5"]}])
    steps = build_lesson(row)
    assert steps[0]["type"] == "move" and "played e4" in steps[0]["text"]
    assert "If Black plays e5" in steps[1]["text"]
    breather = next(s for s in steps if s["type"] == "breather")
    assert breather["heading"] == "Alternate line 1"
    assert len(breather["frames"]) == 0
    assert len(breather["undo"]) == 4
    assert not any(s.get("heading") == "Played line 2" for s in steps)
    assert steps[-1]["type"] == "end"
    played_steps = [s for s in steps if s.get("heading") == "Move analysis"]
    assert [s["line_step"] for s in played_steps] == list(range(1, len(played_steps) + 1))
    assert all(s["line_total"] == len(played_steps) for s in played_steps)
    row.label = "Best"
    assert build_lesson(row) == []
    capture = chess.Board("4k3/8/2p5/3p4/4P3/8/8/4K3 w - - 0 1")
    assert trade_line(capture, capture.parse_san("exd5"))["score"] == 0


def test_trade_dedup_uses_final_position_and_rights():
    from ml.coaching.board_lesson import state_key, exploration_lesson
    start = chess.Board("4k3/8/8/8/p6p/8/8/R3K2R w - - 0 1")
    a, b = start.copy(), start.copy()
    for u in ["a1a4", "e8e7", "h1h4", "e7e8"]:
        a.push_uci(u)
    for u in ["h1h4", "e8e7", "a1a4", "e7e8"]:
        b.push_uci(u)
    assert state_key(a) == state_key(b)
    b.remove_piece_at(chess.H4)
    b.set_piece_at(chess.H4, chess.Piece(chess.BISHOP, chess.WHITE))
    assert state_key(a) != state_key(b)
    assert len(exploration_lesson(start.fen(), "a1a4", "Best")) == 1
    initial = chess.Board()
    for label in ("Best", "Excellent", "Book", "Good", None):
        lesson = exploration_lesson(initial.fen(), "e2e4", label)
        assert len(lesson) == 1 and lesson[0]["type"] == "move"


def test_single_step_explains_only_legal_preventions_and_exchanges():
    from ml.coaching.board_lesson import exploration_lesson
    board = chess.Board()
    for san in ("e4", "e5"):
        board.push_san(san)
    lesson = exploration_lesson(board.fen(), board.parse_san("Nf3").uci(), "Best")
    assert len(lesson) == 1
    parts = lesson[0]["parts"]
    assert "Nf3" in lesson[0]["text"] and "black pawn on e5" in lesson[0]["text"]
    assert "Qh4" not in lesson[0]["text"] and "Qg5" not in lesson[0]["text"]
    assert "(a)" not in lesson[0]["text"] and "(b)" not in lesson[0]["text"]
    assert {a["kind"] for a in parts[0]["arrows"]} >= {"move", "attack"}
    assert all("opponent" not in p["text"].lower() for p in parts)


def test_prevention_omits_old_control_and_single_capture_lines():
    from ml.coaching.board_lesson import exploration_lesson
    b = play("e4 e5 Nc3")
    lesson = exploration_lesson(b.fen(), b.parse_san("Bc5").uci(), "Good")[0]
    text = lesson["text"]
    assert "d4" in text and "Bxd4" in text and any(word in text for word in ("prevent", "discourag", "risky"))
    assert "playing b4" not in text
    assert "After d4" not in text
    assert "checked sequence" not in text


def test_sacrifice_requires_winning_engine_line_and_concrete_followup():
    from ml.coaching.board_lesson import sacrifice_in_line, move_step, frame
    b = play("e4 e5 Nf3 d6 d4 Bg4 dxe5 Bxf3 Qxf3 dxe5 Bc4 Nf6 Qb3 Qe7 Nc3 c6 Bg5 b5 Nxb5 cxb5 Bxb5+ Nbd7 O-O-O Rd8 Rxd7 Rxd7 Rd1 Qe6 Bxd7+ Nxd7")
    line, cursor = [], b.copy()
    for san in ("Qb8+", "Nxb8", "Rd8#"):
        move = cursor.parse_san(san)
        line.append(move.uci())
        cursor.push(move)
    assert sacrifice_in_line(b, line, {"mate": 2})["mate"] == "Rd8#"
    assert sacrifice_in_line(b, line, {"cp": 0}) is None
    assert sacrifice_in_line(b, line[:2], {"mate": 2}) is None
    row = SimpleNamespace(label="Mistake", fen_before=b.fen(), uci=line[0],
                          after_lines=[{"mate": 2, "uci": line[1:]}], lines=[])
    from ml.coaching.board_lesson import build_lesson, find_brilliant
    steps = build_lesson(row)
    normal = next(s for s in steps if s.get("heading") == "Move analysis")
    assert normal["parts"][0]["arrows"][0]["kind"] == "move"
    brilliant = next(s for s in steps if s.get("heading") == "Brilliant line" and s["type"] == "move")
    assert brilliant["parts"][0]["arrows"][0]["kind"] == "sacrifice"
    assert brilliant["frames"][0]["uci"] == line[0]
    prior = play("e4 e5 Nf3 d6 d4 Bg4 dxe5 Bxf3 Qxf3 dxe5 Bc4 Nf6 Qb3 Qe7 Nc3 c6 Bg5 b5 Nxb5 cxb5 Bxb5+ Nbd7 O-O-O Rd8 Rxd7 Rxd7 Rd1 Qe6")
    prefix = []
    for san in ("Bxd7+", "Nxd7"):
        m = prior.parse_san(san)
        prefix.append(m.uci())
        prior.push(m)
    prior.pop()
    prior.pop()
    assert find_brilliant(prior, prefix + line, {"mate": 3})[0] == 2


def test_capture_explanation_keeps_hypothetical_move_arrow(monkeypatch):
    from ml.coaching.board_lesson import exploration_lesson
    b = chess.Board("4k3/3b4/8/8/4P3/8/8/4K3 b - - 0 1")
    after = b.copy()
    after.push_san("Bf5")
    mock_engine_line(monkeypatch, after, "e4f5")
    step = exploration_lesson(b.fen(), b.parse_san("Bf5").uci(), "Good")[0]
    for part in step["parts"]:
        if any(a["from"] == "e4" and a["to"] == "f5" for a in part["arrows"]):
            assert part["arrows"][0]["kind"] == "move"
            assert part["arrows"][0]["from"] == "d7"
            assert "positive exchange for White" in part["text"]
            break
    else:
        raise AssertionError("Expected a capture of the offered bishop")


def test_exchange_options_and_numbered_sequences_are_grouped(monkeypatch):
    from ml.coaching import board_lesson
    from ml.coaching.board_lesson import exploration_lesson
    monkeypatch.setattr(board_lesson, "opponent_top_moves", lambda _: frozenset({"b5b4"}))
    b = chess.Board("4k3/8/8/1p6/r7/8/2B5/R3K3 w - - 0 1")
    after = b.copy()
    after.push_san("Rxa4")
    after.push_uci("b5b4")
    # The prevention is a hypothetical White response after ...b4.
    mock_engine_line(monkeypatch, after, "a4b4")
    parts = exploration_lesson(b.fen(), b.parse_san("Rxa4").uci(), "Good")[0]["parts"]
    option = next(p for p in parts if [a["kind"] for a in p["arrows"]][-2:] == ["move", "trade_gain"])
    assert all(not a.get("label") for a in option["arrows"])
    assert "preventing " in option["text"] and "(a)" not in option["text"]
    assert [a["kind"] for a in option["arrows"]][-2:] == ["move", "trade_gain"]
    # The original rook capture is already favourable for White; do not
    # present Black's losing reply as an exchange opportunity.
    assert not any([a.get("label") for a in p["arrows"]] == ["1", "2", "3"] for p in parts)
    b = chess.Board("4k3/8/8/1p6/p7/8/2B5/R3K3 w - - 0 1")
    after = b.copy()
    after.push_san("Rxa4")
    mock_engine_line(monkeypatch, after, "b5a4 c2a4")
    parts = exploration_lesson(b.fen(), b.parse_san("Rxa4").uci(), "Good")[0]["parts"]
    exchange = next(p for p in parts if [a["label"] for a in p["arrows"] if "label" in a] == ["1", "2", "3"])
    assert "positive exchange for Black" in exchange["text"]


def test_opponent_moves_are_single_step_without_search(client, monkeypatch):
    from ml.coaching import board_lesson
    def forbidden(*args, **kwargs):
        raise AssertionError("Opponent moves must not search continuations")
    monkeypatch.setattr(board_lesson, "build_lesson", forbidden)
    monkeypatch.setattr(board_lesson, "sacrifice_in_line", forbidden)
    pgn = '[White "White"]\n[Black "Black"]\n[Result "*"]\n\n1. e4 e5 2. Nf3 Nc6 *'
    game = client.post("/api/library/games/import-pgn", json={"pgn": pgn, "colour": "white"}).json()
    run = client.post(f"/api/reviews/games/{game['id']}", json={"mode": "quick"}).json()
    from app.database import get_db
    from app.main import app
    from app.models import AnalyzedMove
    dependency = app.dependency_overrides[get_db]()
    db = next(dependency)
    row = db.get(AnalyzedMove, (run["id"], 4))
    row.label = "Good"
    # The review endpoint reads prepared observations only. Simulate the
    # classification-time preparation for this manually changed label.
    from app import board_observations
    from app.study_models import BoardObservation
    from types import SimpleNamespace
    data = board_observations.prepare(SimpleNamespace(
        ply=4, colour="black", fen_before=row.fen_before, uci=row.uci), "white")
    existing = db.get(BoardObservation, (run["id"], 4))
    if existing:
        existing.data, existing.version = data, board_observations.VERSION
    else:
        db.add(BoardObservation(analysis_id=run["id"], ply=4,
                                version=board_observations.VERSION, data=data))
    monkeypatch.setattr(board_lesson, "quick_lesson", forbidden)
    db.commit()
    response = client.get(f"/api/reviews/{run['id']}/insights/4?human=true&board_only=true")
    assert response.status_code == 200
    data = response.json()
    assert not data["human_available"] and not data["use_llm"]
    assert len(data["steps"]) == 1 and data["steps"][0]["section"] == "opponent"
    assert "Black played Nc6" in data["steps"][0]["text"]
    assert "line" not in data["steps"][0]
    for ply in (1, 4):
        row = db.get(AnalyzedMove, (run["id"], ply))
        for label in ("Book", "Best", "Excellent"):
            row.label = label
            db.commit()
            response = client.get(f"/api/reviews/{run['id']}/insights/{ply}?human=true&board_only=true")
            assert response.json() == {"steps": [], "use_llm": False, "human_available": False}
    dependency.close()


def test_opponent_current_move_has_full_evidence_without_extra_lines(monkeypatch):
    from ml.coaching.board_lesson import quick_lesson
    b = chess.Board("4k3/8/8/1p6/p7/8/2B5/R3K3 w - - 0 1")
    after = b.copy()
    after.push_san("Rxa4")
    mock_engine_line(monkeypatch, after, "b5a4 c2a4")
    steps = quick_lesson(b.fen(), b.parse_san("Rxa4").uci())
    assert len(steps) == 1 and "line" not in steps[0]
    assert any([a["label"] for a in p["arrows"] if "label" in a] == ["1", "2", "3"]
               for p in steps[0]["parts"])
    assert not any(a["kind"] == "sacrifice" for p in steps[0]["parts"] for a in p["arrows"])


def test_future_even_exchange_is_not_called_prevention():
    from ml.coaching.board_lesson import exploration_lesson
    b = play("e4")
    step = exploration_lesson(b.fen(), b.parse_san("e5").uci(), "Good")[0]
    equal = next(p for p in step["parts"] if "leaving an even exchange" in p["text"])
    assert any(f"if white {verb} d4" in equal["text"].lower() for verb in ("plays", "responds with", "replies with", "then plays", "answers with"))
    assert "prevents" not in equal["text"]
    assert any(a["kind"] == "trade_even" for a in equal["arrows"])

def test_prevention_requires_a_top_three_skipped_turn_move(monkeypatch):
    from ml.coaching import board_lesson
    b = play("e4 e5 Nc3")
    move = b.parse_san("Bc5")
    monkeypatch.setattr(board_lesson, "opponent_top_moves", lambda _: frozenset())
    text = board_lesson.exploration_lesson(b.fen(), move.uci(), "Good")[0]["text"]
    assert "prevent" not in text and "Bxd4" not in text
    monkeypatch.setattr(board_lesson, "opponent_top_moves", lambda _: frozenset({"d2d4"}))
    text = board_lesson.exploration_lesson(b.fen(), move.uci(), "Good")[0]["text"]
    assert "d4" in text and "Bxd4" in text and any(word in text for word in ("prevent", "discourag", "risky"))


def test_unblocked_slider_lines_and_ranked_knight_destinations(monkeypatch):
    from ml.coaching import board_lesson
    b = chess.Board("4k3/p7/8/8/8/8/B7/R3K3 w - - 0 1")
    move = b.parse_san("Bb3")
    after = b.copy()
    after.push(move)
    lines = board_lesson.opened_slider_lines(b, after, move)
    assert (chess.A1, chess.A7, chess.ROOK) in lines
    b = chess.Board("4k3/8/8/8/8/2B5/8/1N2K3 w - - 0 1")
    move = b.parse_san("Bd4")
    monkeypatch.setattr(board_lesson, "opponent_top_moves", lambda _: frozenset())
    text = board_lesson.exploration_lesson(b.fen(), move.uci(), "Good")[0]["text"]
    assert "opens c3 for the knight" not in text
    monkeypatch.setattr(board_lesson, "opponent_top_moves", lambda _: frozenset({"b1c3"}))
    text = board_lesson.exploration_lesson(b.fen(), move.uci(), "Good")[0]["text"]
    assert "c3" in text and "knight on b1" in text


def test_skipped_turn_ranking_preserves_position_and_expires_en_passant(monkeypatch):
    from ml.coaching import prevention_engine
    b = play("e4")
    captured = []
    def rank(fen):
        captured.append(chess.Board(fen))
        return frozenset({"e7e5"})
    monkeypatch.setattr(prevention_engine, "_top_three", rank)
    assert prevention_engine.opponent_top_moves(b) == frozenset({"e7e5"})
    assert captured[0].turn == chess.WHITE
    assert captured[0].piece_map() == b.piece_map()
    assert captured[0].ep_square is None
    checked = play("e4 e5 Qh5 Nc6 Bc4 Nf6 Qxf7+")
    assert checked.is_check()
    assert not prevention_engine.opponent_top_moves(checked)
    assert len(captured) == 1


def test_opened_lines_add_arrows_without_extra_square_highlights(monkeypatch):
    from ml.coaching import board_lesson
    monkeypatch.setattr(board_lesson, "opponent_top_moves", lambda _: frozenset())
    b = chess.Board()
    step = board_lesson.exploration_lesson(b.fen(), "e2e4", "Good")[0]
    first = step["parts"][0]
    assert "opening lines" in first["text"]
    assert set(first["squares"]) == {"e2", "e4"}
    assert any(a["kind"] == "control" for a in first["arrows"])


def test_blocked_slider_lines_have_arrows_without_square_highlights(monkeypatch):
    from ml.coaching import board_lesson
    monkeypatch.setattr(board_lesson, "opponent_top_moves", lambda _: frozenset({"c4e2"}))
    b = chess.Board("4k3/8/8/8/2b5/8/3P4/4K3 w - - 0 1")
    step = board_lesson.exploration_lesson(b.fen(), b.parse_san("d3").uci(), "Good")[0]
    blocked = next(p for p in step["parts"] if any(a["from"] == "c4" and a["to"] == "d3" and a["kind"] == "control" for a in p["arrows"]))
    assert "diagonal" in blocked["text"]
    assert "black bishop on c4" in blocked["text"]
    assert any(a["from"] == "c4" and a["to"] == "d3" and a["kind"] == "control" for a in blocked["arrows"])
    assert "c4" not in blocked["squares"] and "e2" not in blocked["squares"]
    assert set(blocked["squares"]) <= {"d2", "d3"}


def test_blocking_a_previously_blocked_line_is_not_reported():
    from ml.coaching.board_lesson import blocked_slider_lines
    b = chess.Board("4k3/8/8/8/2b5/3p4/4P3/4K3 w - - 0 1")
    move = b.parse_san("e3")
    after = b.copy()
    after.push(move)
    assert not blocked_slider_lines(b, after, move)


def test_blocked_diagonals_require_a_ranked_slider_move(monkeypatch):
    from ml.coaching import board_lesson
    b = chess.Board("4k3/8/8/8/2b5/8/3P4/4K3 w - - 0 1")
    move = b.parse_san("d3")
    after = b.copy()
    after.push(move)
    monkeypatch.setattr(board_lesson, "opponent_top_moves", lambda _: frozenset({"c4b5"}))
    assert not board_lesson.blocked_slider_lines(b, after, move)
    monkeypatch.setattr(board_lesson, "opponent_top_moves", lambda _: frozenset({"c4e2"}))
    assert board_lesson.blocked_slider_lines(b, after, move)
    b.set_piece_at(chess.C4, chess.Piece(chess.QUEEN, chess.BLACK))
    after = b.copy()
    after.push(move)
    assert board_lesson.blocked_slider_lines(b, after, move)
    monkeypatch.setattr(board_lesson, "opponent_top_moves", lambda _: frozenset({"c4b4"}))
    assert not board_lesson.blocked_slider_lines(b, after, move)


def test_blocked_straight_lines_also_require_top_three(monkeypatch):
    from ml.coaching import board_lesson
    for piece in ("r", "q"):
        b = chess.Board(f"4k3/8/8/8/2{piece}5/8/2P5/4K3 w - - 0 1")
        move = b.parse_san("c3")
        after = b.copy()
        after.push(move)
        monkeypatch.setattr(board_lesson, "opponent_top_moves", lambda _: frozenset({"c4b4"}))
        assert not board_lesson.blocked_slider_lines(b, after, move)
        monkeypatch.setattr(board_lesson, "opponent_top_moves", lambda _: frozenset({"c4c2"}))
        # c2 is occupied by a white pawn and lies beyond the new blocker.
        assert board_lesson.blocked_slider_lines(b, after, move)


def test_hypothetical_capture_does_not_repeat_the_movers_turn(monkeypatch):
    from ml.coaching import board_lesson
    monkeypatch.setattr(board_lesson, "opponent_top_moves", lambda _: frozenset())
    monkeypatch.setattr(board_lesson, "top_moves", lambda _: frozenset())
    b = chess.Board()
    frames = []
    for uci in ("e2e4", "e7e5", "b1c3", "g8f6", "g1f3",
                "b8c6", "f1b5", "c6d4", "f3d4", "e5d4"):
        m = chess.Move.from_uci(uci)
        frames.append(board_lesson.frame(b, m))
    hypothetical = b.copy()
    hypothetical.push_uci("e4e5")
    hypothetical.turn = chess.WHITE
    hypothetical.ep_square = None
    mock_engine_line(monkeypatch, hypothetical, "e5f6 d8f6")
    step = board_lesson.move_step(b, chess.Move.from_uci("e4e5"),
                                 frames, "alternative", chess.WHITE, set(), line_ply=11)
    assert "If White responds with exf6" not in step["text"]
    assert "If White plays exf6" in step["text"]
    assert "gets another turn" not in step["text"]
    # The engine can prefer a different capture to the first legal one.
    assert "Black can take with Qxf6" in step["text"]
    assert "Black can take with dxc3" not in step["text"]


def test_hanging_piece_includes_discovered_exposure(monkeypatch):
    from ml.coaching import board_lesson
    monkeypatch.setattr(board_lesson, "opponent_top_moves", lambda _: frozenset())
    monkeypatch.setattr(board_lesson, "top_moves", lambda _: frozenset())
    b = chess.Board("3rk3/8/8/8/8/3B4/8/3R3K w - - 0 1")
    step = board_lesson.exploration_lesson(b.fen(), b.parse_san("Bc4").uci(), "Good")[0]
    hanging = next(p for p in step["parts"] if "rook on d1" in p["text"] and any(a["from"] == "d8" and a["to"] == "d1" for a in p["arrows"]))
    assert hanging["tone"] == "negative"
    assert {"from": "d8", "to": "d1", "kind": "attack"} in hanging["arrows"]
    defended = chess.Board("3rk3/8/8/8/8/8/4R3/4K3 w - - 0 1")
    defended.push_san("Rd2")
    assert board_lesson.hanging_capture(defended, chess.D2) is None


def test_insight_tones_distinguish_gains_and_losses():
    from ml.coaching.board_lesson import insight_tone
    assert insight_tone("It protects the pawn.", [{"kind": "defend"}]) == "positive"
    assert insight_tone("It no longer controls d4.", [{"kind": "lost_control"}]) == "negative"
