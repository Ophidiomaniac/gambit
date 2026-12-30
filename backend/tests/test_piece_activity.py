import chess

from ml.coaching.board_lesson import exploration_lesson
from ml.coaching.piece_activity import (
    advance_unmoved, initial_unmoved, history_unmoved, unmoved_positions,
)


def test_development_only_for_a_piece_known_to_be_unmoved():
    board = chess.Board()
    unmoved = initial_unmoved(board)
    move = board.parse_san("Nc3")
    text = exploration_lesson(board.fen(), move.uci(), None, unmoved)[0]["text"]
    assert "developing the knight" in text
    history = []
    for san in ("Nc3", "a6", "Nb1", "a5"):
        move = board.parse_san(san)
        history.append(move.uci())
        unmoved = advance_unmoved(board, move, unmoved)
        board.push(move)
    assert chess.B1 not in unmoved
    assert history_unmoved(chess.STARTING_FEN, history, board.fen()) == unmoved
    text = exploration_lesson(board.fen(), board.parse_san("Na3").uci(), None, unmoved)[0]["text"]
    assert "more active position" in text
    assert "developing" not in text


def test_quiet_equal_activity_and_existing_insights_are_unchanged():
    board = chess.Board()
    text = exploration_lesson(board.fen(), board.parse_san("h3").uci(), None, initial_unmoved(board))[0]["text"]
    assert text == "This move is alright."
    step = exploration_lesson(board.fen(), board.parse_san("h3").uci(), None, initial_unmoved(board))[0]
    assert step["silent"] is True
    text = exploration_lesson(board.fen(), board.parse_san("e4").uci(), None, initial_unmoved(board))[0]["text"]
    assert "opening lines" in text
    assert "developing" not in text


def test_castling_marks_rook_moved_and_unknown_history_stays_unknown():
    board = chess.Board()
    moves = [chess.Move.from_uci(u) for u in ("e2e4", "e7e5", "g1f3", "b8c6", "f1e2", "g8f6", "e1g1", "a7a6")]
    states = unmoved_positions(board, moves)
    assert chess.H1 not in states[7]
    assert chess.E1 not in states[7]
    assert history_unmoved("8/8/8/8/8/8/8/K6k w - - 0 1", [], board.fen()) is None


def test_forks_exclude_pawns_and_report_legal_defenders():
    from ml.coaching.board_lesson import exploration_lesson
    board = chess.Board()
    for san in ("e4", "e5", "Nf3", "Nc6"):
        board.push_san(san)
    step = exploration_lesson(board.fen(), board.parse_san("Nxe5").uci(), None)[0]
    assert not any(m["kind"] == "fork" for p in step["parts"] for m in p.get("markers", []))

    board = chess.Board("6k1/1p3r2/2b5/8/8/5N2/8/K7 w - - 0 1")
    step = exploration_lesson(board.fen(), board.parse_san("Ne5").uci(), None)[0]
    fork = next(p for p in step["parts"] if any(m["kind"] == "fork" for m in p.get("markers", [])))
    assert "protected by" in fork["text"]
    assert "positive exchange" in fork["text"] or "even exchange" in fork["text"]
    assert "negative exchange" not in fork["text"]


def test_defense_requires_a_non_losing_legal_recapture():
    from ml.coaching.board_lesson import trade_line
    from ml.coaching.board_insights import defense_survives

    def score(board, move):
        result = trade_line(board, move)
        return result["score"] if result else None

    board = chess.Board("r1bqk2r/2pp1ppp/p1n2n2/1pb1p3/3PP3/1BN2N2/PPP2PPP/R1BQK2R b KQkq - 0 1")
    assert board.is_valid()
    assert not defense_survives(board, chess.D1, chess.D4, chess.WHITE, score)
    before = board.copy()
    before.turn = chess.WHITE
    before.remove_piece_at(chess.D4)
    before.set_piece_at(chess.D2, chess.Piece(chess.PAWN, chess.WHITE))
    step = exploration_lesson(before.fen(), "d2d4", None)[0]
    assert not any("queen on d1 protects" in p["text"] for p in step["parts"])

    safe = chess.Board("7k/8/8/4p3/3P4/5N2/8/3QK3 b - - 0 1")
    assert defense_survives(safe, chess.D1, chess.D4, chess.WHITE, score)


def test_losing_capture_is_not_an_attack_and_all_safe_defenders_are_named():
    board = chess.Board("r6k/p7/8/1B6/8/8/8/7K b - - 0 1")
    step = exploration_lesson(board.fen(), "a7a6", None)[0]
    assert "under attack" not in step["text"]
    assert "White can capture the pawn on a6" not in step["text"]

    board = chess.Board("r6k/pp6/8/1P6/8/8/8/7K b - - 0 1")
    step = exploration_lesson(board.fen(), "a7a6", None)[0]
    text = step["text"]
    assert "black pawn on a6" in text and ("under attack" in text.lower() or "is attacked" in text.lower())
    assert "black rook on a8" in text and "black pawn on b7" in text


def test_retreat_explains_the_verified_attack_before_activity():
    board = chess.Board()
    for san in ("e4", "e5", "Nf3", "Nc6", "Bb5", "a6"):
        board.push_san(san)
    step = exploration_lesson(board.fen(), board.parse_san("Ba4").uci(), None)[0]
    assert step["parts"][0]["text"].startswith("White played Ba4, escaping the attack by the black pawn on a6")
    assert "less active" not in step["text"]
    assert any(a["from"] == "a6" and a["to"] == "b5" for a in step["parts"][0]["arrows"])


def test_unprofitable_attack_does_not_explain_a_retreat():
    from ml.coaching.board_lesson import escaped_attack
    board = chess.Board("7k/8/b7/1P6/8/8/8/1R5K w - - 0 1")
    move = board.parse_san("b6")
    after = board.copy()
    after.push(move)
    assert escaped_attack(board, after, move) is None


def test_knight_bishop_recapture_is_an_even_exchange():
    from ml.coaching.board_lesson import trade_line

    board = chess.Board("7k/8/2r1b3/8/8/5N2/8/7K w - - 0 1")
    board.push_san("Nd4")
    board.turn = chess.WHITE
    bishop_trade = trade_line(board, board.parse_san("Nxe6"))
    rook_trade = trade_line(board, board.parse_san("Nxc6"))
    assert bishop_trade["score"] == 0
    assert rook_trade["score"] > 0
    board.pop()
    step = exploration_lesson(board.fen(), "f3d4", None)[0]
    fork = next(p for p in step["parts"] if any(m["kind"] == "fork" for m in p.get("markers", [])))
    assert "even exchange" in fork["text"]
    assert "positive exchange" in fork["text"]


def test_hanging_piece_shows_lost_defender_and_attacker_separately():
    board = chess.Board("7k/8/2r1b3/8/3N4/8/8/7K b - - 0 1")
    step = exploration_lesson(board.fen(), board.parse_san("Rc5").uci(), None)[0]
    part = next(p for p in step["parts"] if "bishop on e6" in p["text"] and p.get("tone") == "negative")
    arrows = part["arrows"]
    assert any(a["from"] == "c6" and a["to"] == "e6" and a["kind"] == "hanging" for a in arrows)
    assert any(a["from"] == "d4" and a["to"] == "e6" and a["kind"] == "attack" for a in arrows)
    assert not any(a["from"] == "d4" and a["kind"] == "hanging" for a in arrows)


def test_capture_can_escape_king_attack_without_lost_control_distraction():
    board = chess.Board("7k/8/4N3/8/4r3/5K2/8/8 b - - 0 1")
    step = exploration_lesson(board.fen(), board.parse_san("Rxe6").uci(), None)[0]
    assert "capturing the knight and escaping the white king's attack" in step["text"]
    assert "no longer controls" not in step["text"]
    assert any(a["from"] == "f3" and a["to"] == "e4" and a["kind"] == "attack"
               for part in step["parts"] for a in part["arrows"])


def test_check_is_spoken_once_and_keeps_king_cue():
    board = chess.Board("7k/8/8/8/8/8/4r3/K7 b - - 0 1")
    step = exploration_lesson(board.fen(), board.parse_san("Re1+").uci(), None)[0]
    assert "Re1+" in step["text"]
    assert "gives check" not in step["text"]
    assert not step["silent"]
    assert any(a["to"] == "a1" and a["kind"] == "attack"
               for part in step["parts"] for a in part["arrows"])


def test_promotions_are_explained_including_underpromotion_and_capture():
    board = chess.Board("7k/P7/8/8/8/8/8/7K w - - 0 1")
    for san, kind in (("a8=Q+", "queen"), ("a8=N", "knight")):
        step = exploration_lesson(board.fen(), board.parse_san(san).uci(), None)[0]
        assert f"promoting the pawn to a {kind}" in step["text"]
        assert not step["silent"]
    board = chess.Board("1r5k/P7/8/8/8/8/8/7K w - - 0 1")
    step = exploration_lesson(board.fen(), board.parse_san("axb8=Q+").uci(), None)[0]
    assert "capturing the rook and promoting the pawn to a queen" in step["text"]
    assert not step["silent"]


def test_en_passant_explains_the_captured_pawns_actual_square():
    for fen, san, square in (
        ("7k/8/8/3pP3/8/8/8/7K w - d6 0 1", "exd6", "d5"),
        ("7k/8/8/8/3Pp3/8/8/7K b - d3 0 1", "exd3", "d4"),
    ):
        board = chess.Board(fen)
        step = exploration_lesson(fen, board.parse_san(san).uci(), None)[0]
        assert f"capturing the pawn on {square} en passant" in step["text"]
        assert square in step["parts"][0]["squares"]
        assert not step["silent"]


def test_issue_classes_explain_en_passant_instead_of_silent_fallback():
    board = chess.Board("7k/8/8/8/3p4/8/2P5/7K w - - 0 1")
    move = board.parse_san("c4")
    for label in ("Inaccuracy", "Mistake", "Miss", "Blunder"):
        step = exploration_lesson(board.fen(), move.uci(), label,
                                  reply=["d4c3"], alternative="h1h2")[0]
        assert not step["silent"]
        assert "Black can answer with dxc3 en passant, capturing the pawn on c4" in step["text"]
        assert "White could instead play Kh2" in step["text"]
        assert "This move is alright" not in step["text"]
        assert any(a["from"] == "d4" and a["to"] == "c3" and a["kind"] == "attack"
                   for part in step["parts"] for a in part["arrows"])


def test_issue_context_rejects_illegal_engine_lines():
    board = chess.Board()
    step = exploration_lesson(board.fen(), "e2e4", "Blunder",
                              reply=["a1a8"], alternative="a1a8")[0]
    assert not step["silent"]
    assert "a blunder" in step["text"]


def test_issue_context_includes_verified_mate_for_the_opponent():
    board = chess.Board("7k/8/8/8/3p4/8/2P5/7K w - - 0 1")
    step = exploration_lesson(board.fen(), "c2c4", "Blunder",
                              reply=["d4c3"], mate=-22)[0]
    assert "Black can force checkmate in 22 moves" in step["text"]
    assert "en passant" in step["text"]


def test_opponent_quick_lesson_also_explains_errors():
    from ml.coaching.board_lesson import quick_lesson
    board = chess.Board("7k/8/8/8/3p4/8/2P5/7K w - - 0 1")
    step = quick_lesson(board.fen(), "c2c4", label="Mistake", reply=["d4c3"])[0]
    assert step["section"] == "opponent"
    assert "Black can answer with dxc3 en passant" in step["text"]
    assert not step["silent"]


def test_short_mate_plan_contains_only_a_complete_legal_variation():
    board = chess.Board("8/8/8/8/8/5k2/P4q2/7K w - - 0 1")
    step = exploration_lesson(board.fen(), "a2a3", "Blunder",
                              reply=["f2g2"], mate=-1)[0]
    plan = next(p["mate_plan"] for p in step["parts"] if "mate_plan" in p)
    assert plan["side"] == "black"
    assert plan["moves"] == [{"uci": "f2g2", "san": "Qg2#"}]
    assert plan["frames"][-1]["kind"] == "checkmate"
    assert "a blunder" in step["text"]
    after = board.copy()
    after.push_uci("a2a3")
    from ml.coaching.board_lesson import short_mate_plan
    assert short_mate_plan(after, ["f2e1"], -2) is None
    assert short_mate_plan(after, ["f2g2"], -22) is None
