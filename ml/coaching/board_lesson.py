"""Move-sized, replayable board lessons. All claims originate in legal board states."""
import chess
from ml.coaching.board_tactics import ray_motifs
from ml.coaching.board_insights import (
    VALUE, color_name, piece_name, names, influence_allowed, competitive,
)

def cue(src, dst, kind):
    return {"from": chess.square_name(src), "to": chess.square_name(dst), "kind": kind}

def frame(board, move):
    san = board.san(move)
    board.push(move)
    return {"fen": board.fen(), "san": san, "uci": move.uci()}

def state_key(board):
    return " ".join(board.fen(en_passant="legal").split()[:4])

def position_key(board, move):
    # Ignore move clocks. Preserve legal en-passant and castling rights.
    return (state_key(board),
            move.to_square, board.piece_type_at(move.to_square))

def capture_value(board, move):
    victim = chess.PAWN if board.is_en_passant(move) else board.piece_type_at(move.to_square)
    return VALUE.get(victim, 0) + (VALUE[move.promotion] - VALUE[chess.PAWN] if move.promotion else 0)

def trade_line(board, move, node_limit=600, depth_limit=7):
    """Bounded capture-only minimax, including counter-captures on other squares.

    Either side may stop. Quiet moves and intermediate checks require engine
    analysis. Return no assessment if the search cannot finish within its budget.
    """
    if move not in board.legal_moves or not board.is_capture(move):
        return None
    work = board.copy(stack=False)
    nodes = 0
    def search(b, squares, depth):
        nonlocal nodes
        nodes += 1
        if nodes > node_limit:
            raise OverflowError
        captures = [m for m in b.legal_moves if b.is_capture(m) and
                    (m.to_square in squares or
                     (b.piece_type_at(m.to_square) not in (None, chess.PAWN, chess.KING)))]
        if not captures:
            return 0, []
        if depth >= depth_limit:
            raise OverflowError
        best, line = 0, []
        for m in sorted(captures, key=lambda x: (x.to_square not in squares, -capture_value(b, x))):
            gain = capture_value(b, m)
            b.push(m)
            try:
                response, tail = search(b, squares | {m.to_square}, depth + 1)
            finally:
                b.pop()
            if gain - response > best:
                best, line = gain - response, [m.uci()] + tail
        return best, line
    gain = capture_value(work, move)
    work.push(move)
    try:
        response, tail = search(work, {move.to_square}, 1)
    except OverflowError:
        return None
    return {"score": gain - response, "moves": [move.uci()] + tail}

def hypothetical_capture(board, source, target, side):
    b = board.copy(stack=False)
    b.turn = side
    b.ep_square = None
    if not b.is_valid():
        return None
    options = [m for m in b.legal_moves if m.from_square == source and
               m.to_square == target and b.is_capture(m)]
    if not options:
        return None
    return trade_line(b, options[0])

def move_step(before, move, frames, section, prefix, trade_seen):
    side = before.turn
    src, dst = move.from_square, move.to_square
    piece = before.piece_at(src)
    san = before.san(move)
    after = before.copy(stack=False)
    after.push(move)
    name = color_name(side).capitalize()
    verb = "played" if section == "played" and len(frames) == 1 else "can play"
    if verb != "played" and side != prefix:
        verb = "can reply with"
    start = f"{name} {verb} {san}, moving the {chess.piece_name(piece.piece_type)} from {chess.square_name(src)} to {chess.square_name(dst)}"
    if before.is_capture(move):
        victim = chess.PAWN if before.is_en_passant(move) else before.piece_type_at(dst)
        start += f" and capturing the {chess.piece_name(victim)}"
    start += "."
    parts = [{"text": start, "squares": [chess.square_name(src), chess.square_name(dst)],
              "arrows": [cue(src, dst, "move")]}]
    def add(text, squares, arrows):
        parts.append({"text": text, "squares": list(dict.fromkeys(chess.square_name(s) for s in squares)),
                      "arrows": arrows})
    if after.is_checkmate():
        add("This delivers checkmate.", [dst, after.king(not side)], [cue(dst, after.king(not side), "attack")])
    elif after.is_check():
        king = after.king(not side)
        add("This gives check to the king.", [dst, king], [cue(dst, king, "attack")])

    legal_replies = list(after.legal_moves)
    threatened = {m.to_square for m in legal_replies if after.is_capture(m)}
    reachable = {m.to_square for m in legal_replies}
    # Include stationary pieces whose lines changed when the moved piece vacated
    # its square, including the rook moved by castling.
    for origin, own in sorted(after.piece_map().items()):
        if own.color != side:
            continue
        old_origin = src if origin == dst else origin
        old_piece = before.piece_at(old_origin)
        old = set(before.attacks(old_origin)) if old_piece == own else set()
        now = {s for s in after.attacks(origin) if influence_allowed(after, origin, s)}
        added = now if origin == dst else now - old
        if origin == dst and before.is_castling(move):
            added = now
        friends = [s for s in sorted(added) if after.color_at(s) == side and
                   after.piece_type_at(s) != chess.KING and s in threatened]
        if friends:
            add(f"The {chess.piece_name(own.piece_type)} on {chess.square_name(origin)} protects {names([piece_name(after,s) for s in friends])} under attack.",
                [origin] + friends, [cue(origin, s, "defend") for s in friends])
        enemies = [s for s in sorted(added) if after.color_at(s) == (not side) and
                   after.piece_type_at(s) != chess.KING]
        for target in enemies:
            trade = hypothetical_capture(after, origin, target, side)
            if not trade or trade["score"] < 0:
                continue
            # Check whether the opponent can immediately take the attacker.
            can_take = any(m.to_square == origin and after.is_capture(m)
                           for m in legal_replies)
            if can_take:
                continue
            if len(trade["moves"]) > 1:
                kind = "trade_even" if trade["score"] == 0 else "trade_gain"
                b = after.copy(stack=False)
                b.turn = side
                b.ep_square = None
                captures = []
                for u in trade["moves"]:
                    m = chess.Move.from_uci(u)
                    if m not in b.legal_moves:
                        break
                    turn = color_name(b.turn).capitalize()
                    san_move = b.san(m)
                    k = kind if b.turn == side else ("trade_even" if kind == "trade_even" else "trade_reply")
                    captures.append((turn, san_move, m.from_square, m.to_square, k))
                    b.push(m)
                key = state_key(b)
                if key in trade_seen:
                    continue
                trade_seen.add(key)
                outcome = "an even material balance" if trade["score"] == 0 else f"a gain of about {trade['score']/100:g} material points"
                for j, (turn, san_move, source, target_square, k) in enumerate(captures):
                    action = "can play" if j == 0 else "can then reply with"
                    text = f"{turn} {action} {san_move} in the capture sequence"
                    if j == len(captures)-1:
                        text += f", leaving {outcome} for {name}"
                    add(text + ".", [source, target_square], [cue(source, target_square, k)])
            elif not can_take:
                add(f"The {chess.piece_name(own.piece_type)} on {chess.square_name(origin)} attacks {piece_name(after,target)}.",
                    [origin, target], [cue(origin, target, "attack")])
        controlled = sorted(s for s in added if s != src and s in reachable and not after.piece_at(s))
        if controlled:
            controlled = controlled[:4]
            add(f"The {chess.piece_name(own.piece_type)} on {chess.square_name(origin)} controls {names([chess.square_name(s) for s in controlled])}, squares the opponent can reach next.",
                [origin] + controlled, [cue(origin, s, "control") for s in controlled])
        if origin == dst:
            lost = sorted(s for s in old - now if s in reachable and s != src and not after.piece_at(s))
            if lost:
                add(f"From its new square, the piece no longer controls {names([chess.square_name(s) for s in lost[:4]])}.",
                    lost[:4], [cue(src, s, "control") for s in lost[:4] if s != src])
    old_motifs = {(m["kind"], m["attacker"]["square"], m["front"]["square"], m["behind"]["square"])
                  for m in ray_motifs(before)}
    for motif in ray_motifs(after):
        a, f, back = (motif[k]["square"] for k in ("attacker", "front", "behind"))
        signature = (motif["kind"], a, f, back)
        if motif["attacker"]["colour"] != color_name(side) or signature in old_motifs:
            continue
        aa, ff, bb = map(chess.parse_square, (a, f, back))
        if motif["kind"] == "absolute_pin":
            text = f"The piece on {f} is pinned to the king on {back} by the piece on {a}."
        elif motif["kind"] == "skewer_candidate":
            text = f"The piece on {f} stands in front of {back} on the attack from {a}, a possible skewer."
        else:
            text = f"The piece on {f} shields the piece on {back} from the line on {a}, a relative pin candidate."
        add(text, [aa, ff, bb], [cue(aa, ff, "attack")])
    if dst in threatened and piece.piece_type != chess.KING:
        replies = [m for m in legal_replies if m.to_square == dst and after.is_capture(m)]
        checked = []
        for reply in replies:
            assessment = trade_line(after, reply)
            checked.append(assessment)
            if assessment and assessment["score"] > 0:
                add(f"The opponent can capture the moved piece with {after.san(reply)}; the checked capture sequence favours the opponent.",
                    [reply.from_square, dst], [cue(reply.from_square, dst, "attack")])
                break
        else:
            if checked and all(a is not None for a in checked):
                add("The moved piece is attacked, but the checked capture sequences do not show a material gain for the opponent.",
                    [dst], [])
            elif replies:
                add(f"The opponent can capture the moved piece with {after.san(replies[0])}. The exchange outcome is uncertain.",
                    [replies[0].from_square, dst], [cue(replies[0].from_square, dst, "attack")])
    return {"type": "move", "section": section, "frames": frames, "parts": parts,
            "text": " ".join(p["text"] for p in parts)}

def reply_choices(lines, limit=2):
    if not lines:
        return []
    top, chosen, seen = lines[0], [], set()
    for line in lines:
        path = tuple((line.get("uci") or [])[:7])
        if not path or path in seen:
            continue
        if top.get("mate") is not None or line.get("mate") is not None:
            close = top.get("mate") == line.get("mate")
        else:
            a, b = top.get("cp"), line.get("cp")
            close = a is not None and b is not None and abs(a-b) <= 35
        if chosen and not close:
            continue
        chosen.append(line)
        seen.add(path)
        if len(chosen) == limit:
            break
    return chosen

def build_lesson(move, human_lines=()):
    if move.label.lower() not in {"good","inaccuracy","mistake","miss","blunder","great","brilliant","tricky"}:
        return []
    root = chess.Board(move.fen_before)
    played = chess.Move.from_uci(move.uci)
    if played not in root.legal_moves:
        return []
    paths = []
    for i, reply in enumerate(reply_choices(move.after_lines or [], 2)):
        paths.append(("played", f"played reply line {i+1}", [move.uci] + (reply.get("uci") or [])[:7]))
    if not paths:
        paths.append(("played", "played move", [move.uci]))
    standout = move.label.lower() in {"great","brilliant","tricky"}
    if not standout:
        for i, line in enumerate([l for l in competitive(move.lines or [], root.turn, 3)
                                  if (l.get("uci") or [None])[0] != move.uci][:2]):
            paths.append(("alternative", f"alternative line {i+1}", line["uci"][:8]))
    covered = {path[0] for _, _, path in paths if path}
    for label, path in human_lines:
        if path and path[0] not in covered:
            paths.append(("human", label, path[:8]))
            covered.add(path[0])
    steps, seen, trade_seen, previous = [], {}, set(), []
    for section, title, path in paths:
        common = 0
        while common < min(len(previous), len(path)) and previous[common] == path[common]:
            common += 1
        full_board, full_line = root.copy(stack=False), []
        for u in path:
            try:
                candidate = chess.Move.from_uci(u)
            except ValueError:
                break
            if candidate not in full_board.legal_moves:
                break
            full_line.append(frame(full_board, candidate))
        b = root.copy(stack=False)
        frames = [frame(b, chess.Move.from_uci(u)) for u in path[:common]]
        if steps:
            undo_board = root.copy(stack=False)
            old_frames = []
            for u in previous:
                m = chess.Move.from_uci(u)
                if m not in undo_board.legal_moves:
                    break
                old_frames.append(frame(undo_board, m))
            undo = [old_frames[:i] for i in range(len(old_frames)-1, common-1, -1)]
            prefix = "The lines are the same up to this position. " if common else ""
            intro = ("Let's look at " + title + ".") if section != "alternative" else "Let's look at a better option."
            steps.append({"type": "breather", "frames": list(frames), "undo": undo,
                          "text": prefix + intro, "parts": []})
        for u in path[common:]:
            try:
                candidate = chess.Move.from_uci(u)
            except ValueError:
                break
            if candidate not in b.legal_moves:
                break
            next_board = b.copy(stack=False)
            f = frame(next_board, candidate)
            frames = frames + [f]
            key = position_key(next_board, candidate)
            if key in seen:
                steps.append({"type": "reference", "frames": frames, "parts": [],
                              "text": f"This is the same position as step {seen[key]}."})
            else:
                step = move_step(b, candidate, frames, section, root.turn, trade_seen)
                steps.append(step)
                seen[key] = len(steps)
            steps[-1]["line"] = full_line
            b = next_board
        previous = path[:len(frames)]
    steps.append({"type": "end", "frames": list(frames) if paths else [], "parts": [], "text":
                  "You are good to go. If you have more questions, ask in coach chat."})
    return steps


def exploration_lesson(before, uci, label):
    if not label or label.lower() not in {"good","inaccuracy","mistake","miss","blunder","great","brilliant","tricky"}:
        return []
    board = chess.Board(before)
    move = chess.Move.from_uci(uci)
    if move not in board.legal_moves:
        return []
    after = board.copy(stack=False)
    f = frame(after, move)
    return [move_step(board, move, [f], "played", board.turn, set())]
