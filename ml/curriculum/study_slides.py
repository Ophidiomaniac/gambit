"""Deterministic, board-grounded coach slides for the saved study cases.

These annotations describe observable board changes. Editorial teaching points
come from the curriculum; no model request is needed during a lesson.
"""
from functools import lru_cache

import chess
from ml.curriculum.content import CONTENT


def side(colour):
    return "White" if colour else "Black"


def piece_name(piece):
    return chess.piece_name(piece.piece_type)


def square_name(square):
    return chess.square_name(square)


def targets(board, square, colour):
    return [f"{piece_name(p)} on {square_name(s)}"
            for s in sorted(board.attacks(square))
            if (p := board.piece_at(s)) and p.color != colour]


def describe_position(board):
    colour = board.turn
    king = board.king(colour)
    # Use the same legal exchange check as the move coach before calling a
    # piece vulnerable. Geometric attacks alone can be losing captures.
    from ml.coaching.board_lesson import hanging_capture
    opponent = board.copy(stack=False)
    if not board.is_check():
        opponent.push(chess.Move.null())
    threatened = [f"{piece_name(p)} on {square_name(s)}"
                  for s, p in sorted(board.piece_map().items())
                  if p.color == colour and p.piece_type != chess.KING
                  and board.is_attacked_by(not colour, s)
                  and not board.is_check() and opponent.is_valid()
                  and hanging_capture(opponent, s) is not None]
    text = f"{side(colour)} to move."
    if king is not None:
        text += f" The {side(colour).lower()} king is on {square_name(king)}"
        text += " and is in check." if board.is_check() else "."
    central = {chess.D4, chess.E4, chess.D5, chess.E5}
    pawns = [f"{side(p.color)} {square_name(s)}" for s, p in sorted(board.piece_map().items())
             if s in central and p.piece_type == chess.PAWN]
    if pawns:
        text += " The central pawns are on " + ", ".join(pawns) + "."
    if threatened:
        text += " The " + ", ".join(threatened[:3]) + " could be captured for material if the other side moved next."
    else:
        text += " Look for a move that improves coordination or restricts the other side."
    return text


def describe_move(board, move):
    colour = board.turn
    piece = board.piece_at(move.from_square)
    san = board.san(move)
    after = board.copy(stack=False)
    after.push(move)
    origin, destination = square_name(move.from_square), square_name(move.to_square)
    if board.is_castling(move):
        direction = "kingside" if board.is_kingside_castling(move) else "queenside"
        return (f"{side(colour)} castles {direction} with {san}. The king moves away from the centre "
                "and the rook moves toward the middle. Check the newly connected lines before opening the centre.")
    text = (f"{side(colour)} plays {san}, moving the {piece_name(piece)} "
            f"from {origin} to {destination}.")
    details = []
    if board.is_capture(move):
        victim = board.piece_at(move.to_square)
        details.append("It removes " + ("the " + piece_name(victim) if victim else "the en passant pawn") + " from the board.")
    if move.promotion:
        details.append("The pawn promotes to a " + chess.piece_name(move.promotion) + ".")
    if after.is_checkmate():
        return text + " " + " ".join(details + ["The king is in check with no legal defence, so the game ends in mate."])
    if after.is_check():
        details.append("The check forces the opponent to deal with the king before pursuing another plan.")
    attacked = [s for s in sorted(after.attacks(move.to_square))
                if (p := after.piece_at(s)) and p.color != colour and p.piece_type != chess.KING]
    if attacked:
        names = [f"{piece_name(after.piece_at(s))} on {square_name(s)}" for s in attacked[:3]]
        details.append("The piece now attacks the " + " and ".join(names) + ".")
        if len(attacked) >= 2:
            details.append("The attacks arrive together, so the defender needs to consider both targets.")
        elif attacked:
            target = attacked[0]
            defenders = list(after.attackers(not colour, target))
            if defenders:
                guards = [f"{piece_name(after.piece_at(s))} on {square_name(s)}" for s in defenders[:2]]
                details.append("The target is guarded by the " + " and ".join(guards) +
                               ", so an exchange needs checking before taking it.")
            else:
                details.append("That target has no direct defender in this position; check for a forcing reply before taking it.")
    central = [square_name(s) for s in (chess.D4, chess.E4, chess.D5, chess.E5)
               if after.is_attacked_by(colour, s) and not board.is_attacked_by(colour, s)]
    if central:
        details.append("It adds control of " + " and ".join(central) +
                       ", giving the side more influence over the centre.")
    if piece.piece_type in (chess.KNIGHT, chess.BISHOP) and chess.square_rank(move.from_square) == (0 if colour else 7):
        details.append("The minor piece leaves its starting rank and can join the play.")
    if board.is_attacked_by(not colour, move.from_square) and not after.is_attacked_by(not colour, move.to_square):
        details.append("The piece also steps away from an attacked square.")
    if piece.piece_type == chess.ROOK:
        file = chess.square_file(move.to_square)
        pawns = after.pieces(chess.PAWN, chess.WHITE) | after.pieces(chess.PAWN, chess.BLACK)
        if not any(chess.square_file(s) == file for s in pawns):
            details.append("The rook reaches an open file, where it can work along the whole file.")
    if not details:
        defended = [s for s in after.attacks(move.to_square)
                    if (p := after.piece_at(s)) and p.color == colour]
        if defended:
            names = [f"{piece_name(after.piece_at(s))} on {square_name(s)}" for s in sorted(defended)[:2]]
            details.append("From this square it supports the " + " and ".join(names) + ".")
        else:
            details.append("The piece changes the squares it controls. Compare its new routes with the ones it gave up.")
    return text + " " + " ".join(dict.fromkeys(details))


def line_consequence(start, end):
    values = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9}
    def balance(board, colour):
        return sum(value * (len(board.pieces(piece, colour)) - len(board.pieces(piece, not colour)))
                   for piece, value in values.items())
    change = balance(end, start.turn) - balance(start, start.turn)
    if end.is_checkmate():
        return "The sequence ends in checkmate."
    if change:
        direction = "gains" if change > 0 else "gives up"
        amount = abs(change)
        return (f"Across this sequence, {side(start.turn)} {direction} material worth "
                f"{amount} {'pawn' if amount == 1 else 'pawns'} relative to the starting position.")
    return "The material balance is unchanged across the shown sequence. Compare the activity and king safety in the final position."


def case_chapter(case, definition):
    board = chess.Board(case["fen"])
    start = board.copy(stack=False)
    positions = [{"fen": board.fen(), "san": None, "uci": None}]
    slides = [{"title": case["title"], "text": " ".join(dict.fromkeys((definition, case["teaching_point"]))), "position": 0},
              {"title": "Read the position", "text": describe_position(board), "position": 0}]
    comparisons = {c["ply"]: c for c in case.get("comparisons", [])}
    for ply, uci in enumerate(case["moves"]):
        move = chess.Move.from_uci(uci)
        if move not in board.legal_moves:
            raise ValueError("Illegal study move")
        san, colour = board.san(move), side(board.turn)
        text = f"{colour} played {san}."
        comparison = comparisons.get(ply)
        if comparison:
            alternative = chess.Move.from_uci(comparison["alternative_uci"])
            if alternative in board.legal_moves:
                text += " Compare the stronger continuation, " + board.san(alternative) + "."
            if comparison.get("reply"):
                text += " After the played move, the opponent can answer with " + comparison["reply"] + "."
        board.push(move)
        positions.append({"fen": board.fen(), "san": san, "uci": uci})
        slides.append({"title": f"{colour} plays {san}", "text": text, "position": len(positions)-1, "move_ply": ply})
    # Notes written for the original line are only used at its original root.
    conclusion = line_consequence(start, board)
    if not comparisons and case.get("offset", 0) == 0 and case.get("source_note") != conclusion:
        conclusion = case["source_note"] + " " + conclusion
    conclusion += " " + case["teaching_point"]
    slides.append({"title": "Connect the idea", "text": conclusion, "position": len(positions)-1})
    return {"title": case["title"], "paragraphs": [case["teaching_point"], "Study the position and follow the example one move at a time."],
            "positions": positions, "slides": slides, "question": None, "answer": None}


def chapters_for(kind, lesson_id):
    cases = CONTENT.get("study_examples", {}).get(kind, {}).get(lesson_id)
    if cases is None:
        return None
    if kind == "endgame":
        definition = next(c[2] for c in CONTENT["endgames"]["courses"] if c[0] == lesson_id)
    else:
        items = CONTENT["openings"]["courses"] if kind == "opening" else CONTENT["concepts"]["lessons"]
        definition = next(c["idea"] for c in items if c["id"] == lesson_id)
    return [case_chapter(case, definition) for case in cases]


def board_study_step(chapter, ply):
    """Build a single lesson move with the same evidence and arrows as board review."""
    positions = chapter.get("positions", [])
    if not 0 <= ply < len(positions) - 1:
        raise ValueError("Invalid study move")
    return _board_study_step(positions[ply]["fen"], positions[ply + 1]["uci"])


@lru_cache(maxsize=2048)
def _board_study_step(fen, uci):
    from ml.coaching.board_lesson import move_step, frame
    from ml.coaching.piece_activity import initial_unmoved
    board = chess.Board(fen)
    move = chess.Move.from_uci(uci)
    if move not in board.legal_moves:
        raise ValueError("Illegal study move")
    after = board.copy(stack=False)
    current = frame(after, move)
    step = move_step(board, move, [current], "played", board.turn, set(),
                     unmoved=initial_unmoved(board))
    # A lesson must identify its move even when there are no tactical insights.
    if step.get("silent"):
        text = f"{side(board.turn)} played {board.san(move)}."
        step = {**step, "silent": False, "text": text,
                "parts": [{"text": text, "squares": [], "arrows": []}]}
    return step
