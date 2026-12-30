"""Deterministic, board-grounded coach slides for the saved study cases.

These annotations describe observable board changes. Editorial teaching points
come from the curriculum; no model request is needed during a lesson.
"""
from functools import lru_cache

import chess
import re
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



def study_text_cues(board, text):
    """Ground narrated piece/square references in the displayed position."""
    names = {chess.piece_name(p): p for p in chess.PIECE_TYPES}
    piece_re = re.compile(r"\b(?:(white|black)\s+)?(king|queen|rook|bishop|knight|pawn)s?\b", re.I)
    square_re = re.compile(r"\b[a-h][1-8]\b")
    cues = []

    def add(start, end, squares, arrows=()):
        if end > start and (squares or arrows):
            cues.append({"start": start, "end": end, "squares": list(dict.fromkeys(squares)),
                         "arrows": list(arrows)})

    for sentence in re.finditer(r"[^.!?]+[.!?]?", text):
        value, base = sentence.group(), sentence.start()
        pieces = list(piece_re.finditer(value))
        squares = list(square_re.finditer(value))
        used = set()
        target_links = {}
        tactical = bool(re.search(r"attack|threat|defend|protect|guard|control", value, re.I))
        for n, mention in enumerate(pieces):
            stop = pieces[n + 1].start() if n + 1 < len(pieces) else len(value)
            explicit = re.match(r"\s+(?:is\s+)?on\s+([a-h][1-8])\b", value[mention.end():], re.I)
            colour = {"white": chess.WHITE, "black": chess.BLACK}.get((mention[1] or "").lower())
            kind = names[mention[2].lower()]
            candidates = [sq for sq, p in board.piece_map().items()
                          if p.piece_type == kind and (colour is None or p.color == colour)]
            if explicit:
                sq = chess.parse_square(explicit[1].lower())
                candidates = [sq] if sq in candidates else []
            elif tactical and squares:
                targets = [chess.parse_square(m[0]) for m in squares]
                related = [sq for sq in candidates if any(t != sq and t in board.attacks(sq) for t in targets)]
                if related:
                    candidates = related
            if len(candidates) != 1:
                continue
            origin = candidates[0]
            origin_name = chess.square_name(origin)
            used.add(origin_name)
            arrows = []
            highlighted = [origin_name]
            if tactical:
                for target_match in squares:
                    target = chess.parse_square(target_match[0])
                    if target == origin or target not in board.attacks(origin):
                        continue
                    target_piece = board.piece_at(target)
                    if target_piece and target_piece.color == board.color_at(origin):
                        if not re.search(r"defend|protect|guard", value, re.I):
                            continue
                        arrow_kind = "defend"
                    elif target_piece:
                        if target_piece.piece_type != chess.KING:
                            from ml.coaching.board_lesson import viable_capture
                            if not viable_capture(board, origin, target, board.color_at(origin)):
                                continue
                        arrow_kind = "attack"
                    else:
                        arrow_kind = "control"
                    target_name = chess.square_name(target)
                    highlighted.append(target_name)
                    used.add(target_name)
                    arrow = {"from": origin_name, "to": target_name, "kind": arrow_kind}
                    arrows.append(arrow)
                    target_links.setdefault(target_name, []).append(arrow)
            end = mention.end() + explicit.end() if explicit else stop
            add(base + mention.start(), base + end, highlighted, arrows)
        for match in squares:
            name = match[0]
            if name in target_links:
                links = target_links[name]
                add(base + match.start(), base + match.end(),
                    [name] + [a["from"] for a in links], links)
            elif name not in used:
                add(base + match.start(), base + match.end(), [name])
    return sorted(cues, key=lambda cue: (cue["start"], -cue["end"]))

def case_chapter(case, definition, compact=False):
    board = chess.Board(case["fen"])
    start = board.copy(stack=False)
    positions = [{"fen": board.fen(), "san": None, "uci": None}]
    slides = [{"title": case["title"], "text": " ".join(dict.fromkeys((definition, case["teaching_point"]))), "position": 0},
              {"title": "Read the position", "text": "" if compact else describe_position(board), "position": 0}]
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
    for slide in slides:
        slide["text"] = re.sub(r"\s+", " ", slide["text"]).strip()
        position = chess.Board(positions[slide["position"]]["fen"])
        if not compact:
            slide["cues"] = study_text_cues(position, slide["text"])
    return {"title": case["title"], "paragraphs": [case["teaching_point"], "Study the position and follow the example one move at a time."],
            "positions": positions, "slides": slides, "question": None, "answer": None}


def grouped_chapter(cases, definition, sentences, edges):
    """Show each position and move once while retaining distinct branches and notes."""
    from ml.curriculum.study_layout import position_key
    positions, slides, indices = [], [], {}
    local_moves = 0

    def position(frame):
        key = position_key(chess.Board(frame["fen"]))
        if key not in indices:
            indices[key] = len(positions)
            positions.append(frame)
        return key, indices[key]

    def note(text, at, title):
        fresh = []
        for sentence in re.split(r"(?<=[.!?])\s+(?=[A-Z])", text.strip()):
            normalized = " ".join(sentence.lower().split())
            if normalized and normalized not in sentences:
                sentences.add(normalized)
                fresh.append(sentence)
        if fresh:
            slides.append({"title": title, "text": " ".join(fresh), "position": at})

    for case in cases:
        chapter = case_chapter(case, definition, compact=True)
        frames, original = chapter["positions"], chapter["slides"]
        _, root = position(frames[0])
        # The authored explanation belongs to this case's starting position.
        note(original[0]["text"], root, case["title"])
        for ply, frame in enumerate(frames[1:]):
            before_key, before = position(frames[ply])
            after_key, after = position(frame)
            edge = (before_key, frame["uci"])
            source_slide = original[ply + 2]
            if edge in edges:
                # Keep a distinct screened comparison even when the move was shown.
                if " Compare the stronger continuation," in source_slide["text"]:
                    comparison = "Compare the stronger continuation," + source_slide["text"].split(" Compare the stronger continuation,", 1)[1]
                    note(comparison, after, "Compare the continuation")
                continue
            edges.add(edge)
            slide = {**source_slide, "position": after, "before_position": before,
                     "move_ply": len(edges)-1, "uci": frame["uci"]}
            slides.append(slide)
        # Generic balance reminders add no new teaching. Keep authored notes
        # and concrete consequences, including intentional tactical comparisons.
        conclusion = original[-1]["text"]
        conclusion = conclusion.replace(
            "The material balance is unchanged across the shown sequence. Compare the activity and king safety in the final position.", "")
        _, final = position(frames[-1])
        note(conclusion, final, "Connect the idea")
    for slide in slides:
        if "move_ply" not in slide:
            slide["cues"] = study_text_cues(chess.Board(positions[slide["position"]]["fen"]), slide["text"])
    return {"title": cases[0]["title"], "paragraphs": [definition, "Study the distinct continuations."],
            "positions": positions, "slides": slides, "question": None, "answer": None}


def chapters_for(kind, lesson_id):
    from ml.curriculum.study_layout import layout
    plan = layout(kind, lesson_id)
    if plan is None:
        return None
    cases = CONTENT["study_examples"][kind][lesson_id]
    if kind == "endgame":
        definition = next(c[2] for c in CONTENT["endgames"]["courses"] if c[0] == lesson_id)
    else:
        items = CONTENT["openings"]["courses"] if kind == "opening" else CONTENT["concepts"]["lessons"]
        definition = next(c["idea"] for c in items if c["id"] == lesson_id)
    sentences, edges = set(), set()
    return [grouped_chapter([cases[i] for i in group], definition, sentences, edges) for group in plan[0]]


def board_study_step(chapter, ply):
    """Build a single lesson move with the same evidence and arrows as board review."""
    positions = chapter.get("positions", [])
    slide = next((s for s in chapter.get("slides", []) if s.get("move_ply") == ply), None)
    if slide is None:
        raise ValueError("Invalid study move")
    before = positions[slide.get("before_position", ply)]
    after = positions[slide["position"]]
    return _board_study_step(before["fen"], slide.get("uci", after["uci"]))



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
