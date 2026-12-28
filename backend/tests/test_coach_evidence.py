from types import SimpleNamespace

import chess
import httpx
import pytest

from ml.coaching import evidence, llm, milestones, move_facts, pressure, prompts, strategy


def sample(board, played, best):
    move = chess.Move.from_uci(played)
    after = board.copy()
    after.push(move)
    score = {"cp": 0, "mate": None, "numeric": 0, "white_probability": .5}
    return SimpleNamespace(fen_before=board.fen(), fen_after=after.fen(), uci=played, san=board.san(move),
        colour="white" if board.turn else "black", move_number=board.fullmove_number, label="Mistake",
        cp_loss=80, forced=False, lines=[{"uci": [best], "cp": 20, "mate": None}],
        before_score=score, after_score=score)


def test_comparison_identifies_pieces_and_mate():
    board = chess.Board()
    for san in ("f3", "e5", "g4"):
        board.push_san(san)
    move = sample(board, "a7a6", "d8h4")
    data = evidence.position_evidence(move, rich=True)
    assert data["played_is_top_engine_move"] is False
    assert data["best_move_facts"]["piece"] == "queen"
    assert data["best_move_facts"]["checkmate"] is True
    assert data["strategy"]["best_move"] == "Qh4#"
    assert data["best_line_events"][0]["check"] is True


def test_features_and_lines_are_board_derived():
    board = chess.Board()
    facts = move_facts.describe_move(board, chess.Move.from_uci("g1f3"))
    assert facts["piece"] == "knight" and facts["attacks_enemy_pieces_after"] == []
    developed = board.copy()
    developed.push_san("Nf3")
    assert "d4" in strategy.snapshot(developed)["white"]["central_squares_attacked"]
    assert pressure.tactical_state(board)["side_to_move"] == "white"
    assert len(milestones.along(board, ["e2e4", "e7e5", "bad"])) == 1
    data = evidence.position_evidence(sample(board, "a2a3", "e2e4"), rich=True)
    built = prompts.messages(data, [], "Why?")
    assert built[-1]["role"] == "user" and "Question: Why?" in built[-1]["content"]
    assert "best_move_facts" in built[-1]["content"]


def test_llm_uses_bounded_reasoning_and_keeps_only_answer(monkeypatch):
    captured = {}
    def post(url, **kwargs):
        captured.update(kwargs["json"])
        return httpx.Response(200, request=httpx.Request("POST", url), json={"choices": [{
            "finish_reason": "stop", "message": {"content": "Explanation", "reasoning_content": "private"}}]})
    monkeypatch.setattr(llm.httpx, "post", post)
    answer, _ = llm.complete([{"role": "user", "content": "Why?"}])
    assert answer == "Explanation"
    assert captured["max_tokens"] == 1024 and captured["reasoning_budget_tokens"] == 512
    assert captured["chat_template_kwargs"]["reasoning_effort"] == "medium"


def test_truncated_answers_are_not_saved(monkeypatch):
    def post(url, **kwargs):
        return httpx.Response(200, request=httpx.Request("POST", url), json={"choices": [{
            "finish_reason": "length", "message": {"content": "Partial"}}]})
    monkeypatch.setattr(llm.httpx, "post", post)
    with pytest.raises(llm.CoachUnavailable):
        llm.complete([])


def test_coach_stream_requests_medium_reasoning_and_forwards_visible_deltas(monkeypatch):
    captured = {}
    packets = [
        'data: {"choices":[{"delta":{"reasoning_content":"private thought"}}]}',
        'data: {"choices":[{"delta":{"content":"The move "}}]}',
        'data: {"choices":[{"delta":{"content":"wins space."}}]}',
        "data: [DONE]",
    ]
    class Response:
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def raise_for_status(self): pass
        def iter_lines(self): return iter(packets)
    def open_stream(*args, **kwargs):
        captured.update(kwargs["json"])
        return Response()
    monkeypatch.setattr(llm.httpx, "stream", open_stream)
    assert "".join(llm.stream([{"role": "user", "content": "Why?"}])) == "The move wins space."
    assert captured["stream"] is True and captured["max_tokens"] == 1024
    assert captured["reasoning_budget_tokens"] == 512
    assert captured["chat_template_kwargs"]["reasoning_effort"] == "medium"


def test_personal_context_only_applies_to_owner(client, monkeypatch):
    from tests.test_coaching import seed
    from ml.coaching import learner
    from app.main import app
    from app.database import get_db
    run = seed(client)
    generator = app.dependency_overrides[get_db]()
    db = next(generator)
    try:
        assert learner.context(db, run, {"colour": "white"})["selected_move_is_owner"] is True
        assert learner.context(db, run, {"colour": "black"})["personal_patterns"] == []
        assert learner.context(db, run, {"colour": "black"})["selected_move_is_owner"] is False
    finally:
        generator.close()


def test_coach_separates_played_move_alternatives_from_opponent_replies():
    board = chess.Board()
    played = sample(board, "e2e4", "e2e4")
    played.after_lines = [{"uci": ["c7c5", "g1f3"], "cp": 12}]
    board.push_uci("e2e4")
    following = sample(board, "e7e5", "e7e5")
    facts = evidence.position_evidence(played, rich=True)
    assert facts["lines"][0]["san"][0] == "e4"
    assert facts["reply"]["san"][0] == "c5"
    assert "game_next_move" not in facts
    assert "e5" not in str(facts["reply"])
    assert evidence.position_evidence(played)["reply"]["san"][0] == "c5"


def test_engine_suggestions_use_future_wording():
    from ml.coaching import prompts
    board = chess.Board()
    played = sample(board, "e2e4", "e2e4")
    played.after_lines = [{"uci": ["c7c5"]}]
    facts = evidence.position_evidence(played)
    assert prompts.future_wording("White played e4. In the recorded game, Black responded with c5.", facts) == (
        "White played e4. Black can respond with c5.")

def test_review_prompt_contains_full_boards_and_only_hypothetical_lines():
    board = chess.Board()
    move = sample(board, "a2a3", "e2e4")
    facts = evidence.position_evidence(move, rich=True)
    messages = prompts.review_messages(facts)
    import json
    context = json.loads(messages[1]["content"])
    assert context["before"]["pieces"]["white"]["king"] == ["e1"]
    assert "a3" in context["after"]["pieces"]["white"]["pawn"]
    assert context["alternatives_from_before"][0]["moves"][0] == {"colour": "white", "san": "e4"}
    from ml.coaching.coach_chain import system_prompt
    assert "one natural, concise paragraph for each section" in system_prompt("format", "review")
    assert "never your private reasoning" in messages[0]["content"]


def test_compact_review_input_uses_named_groups_and_engine_replies_only():
    import json
    from ml.coaching import coach_chain
    board = chess.Board()
    move = sample(board, "a2a3", "e2e4")
    move.after_lines = [{"uci": ["e7e5", "g1f3"]}, {"uci": ["c7c5"]}]
    facts = evidence.position_evidence(move, rich=True)
    data = prompts.review_data(facts)
    payload = coach_chain.inference_payload("review", data)["evidence"]
    assert payload["board before"] == board.fen()
    assert payload["move made now"]["notation"] == "a3"
    assert payload["move made now"]["from"] == "a2"
    assert payload["main opponent line"][0]["notation"] == "e5"
    assert payload["main opponent line"][1]["by"] == "white"
    assert "legal_opponent_moves" not in json.dumps(payload)
    assert "moving_piece_before" not in json.dumps(payload)
    assert all("." not in key for key in payload)
    assert data["move_delta"]["legal_opponent_moves"] == []


def test_compact_review_preserves_fork_targets():
    from ml.coaching import compact
    board = chess.Board("3q3k/8/8/4N3/8/8/8/4K3 w - - 0 1")
    move = sample(board, "e5f7", "e5f7")
    facts = evidence.position_evidence(move, rich=True)
    payload = compact.review_evidence(prompts.review_data(facts))
    motifs = payload["move effects"]["moved piece motifs"]
    assert any("black king h8" in m.get("targets", []) and
               "black queen d8" in m.get("targets", []) for m in motifs)


def test_compact_exploration_uses_same_board_and_line_format():
    from ml.coaching import coach_chain, board_tactics
    board = chess.Board()
    move = board.parse_san("e4")
    after = board.copy()
    after.push(move)
    data = {
        "position_before": prompts.board_snapshot(board.fen()),
        "position_after": prompts.board_snapshot(after.fen()),
        "played": {"colour": "white", "san": "e4", "facts": "Pawn advances."},
        "move_delta": board_tactics.move_delta(board, move, include_replies=False),
        "alternatives_to_played_move": [[{"colour": "white", "san": "d4"}]],
        "responses_after_played_move": [[{"colour": "black", "san": "e5"}]],
        "top_response": {"colour": "black", "san": "e5"},
    }
    payload = coach_chain.inference_payload("exploration", data)["evidence"]
    assert payload["move made now"]["notation"] == "e4"
    assert payload["main opponent line"][0]["by"] == "black"
    assert payload["main opponent line"][0]["from"] == "e7"
    assert "legal_opponent_moves" not in str(payload)


def test_opponent_line_includes_board_derived_fork_targets():
    from ml.coaching import coach_chain
    board = chess.Board("k7/8/8/8/4n3/8/P7/3K3R w - - 0 1")
    move = sample(board, "a2a3", "a2a3")
    move.after_lines = [{"uci": ["e4f2"]}]
    data = prompts.review_data(evidence.position_evidence(move, rich=True))
    line = coach_chain.inference_payload("review", data)["evidence"]["main opponent line"]
    assert line[0]["notation"] == "Nf2+"
    assert "white king d1" in line[0]["attacks"]
    assert any(m["type"] == "fork_candidate" and "white rook h1" in m["targets"]
               for m in line[0]["tactical candidates"])
