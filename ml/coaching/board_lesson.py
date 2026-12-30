"""Move-sized, replayable board lessons. All claims originate in legal board states."""
import chess
from ml.coaching.prevention_engine import opponent_top_moves, top_moves
from ml.coaching.board_tactics import ray_motifs
from ml.coaching.board_insights import (
    VALUE, color_name, piece_name, names, influence_allowed,
)

def cue(src, dst, kind, label=None):
    result = {"from": chess.square_name(src), "to": chess.square_name(dst), "kind": kind}
    if label is not None:
        result["label"] = str(label)
    return result

def exchange_result(score, side):
    """Material outcome from the named side's perspective."""
    if score == 0:
        return "an even exchange"
    return f"a {'positive' if score > 0 else 'negative'} exchange for {color_name(side).capitalize()}"


def exchange_sentences(moves, score, side):
    """Connect a legal capture sequence without repeating each side's name."""
    if not moves:
        return ""
    first_side, first_san = moves[0]
    if len(moves) == 1:
        return f"If {first_side} plays {first_san}, the result is {exchange_result(score, side)}."
    second_side, second_san = moves[1]
    text = f"If {first_side} plays {first_san}, {second_side} can take with {second_san}"
    for i in range(2, len(moves), 2):
        mover, san = moves[i]
        if i + 1 < len(moves):
            responder, reply = moves[i + 1]
            text += f". Then, if {mover} recaptures with {san}, {responder} can respond with {reply}"
        else:
            text += f". {mover} can then recapture with {san}"
    return text + f", leaving {exchange_result(score, side)}."


def move_intro(name, san, line_ply):
    if line_ply == 0:
        return f"If {name} plays {san}"
    return (f"Then, if {name} replies with {san}",
            f"If {name} responds with {san}",
            f"If {name} then plays {san}")[line_ply % 3]


def opened_slider_lines(before, after, move):
    """Find stationary bishops and queens whose ray was opened by the move."""
    vacated = move.from_square
    if after.piece_at(vacated) is not None:
        return []
    opened = []
    for origin, piece in after.piece_map().items():
        if (piece.color != before.turn or piece.piece_type not in (chess.BISHOP, chess.ROOK, chess.QUEEN)
                or before.piece_at(origin) != piece or vacated not in before.attacks(origin)):
            continue
        df = chess.square_file(vacated) - chess.square_file(origin)
        dr = chess.square_rank(vacated) - chess.square_rank(origin)
        if not (df or dr):
            continue
        df = (df > 0) - (df < 0)
        dr = (dr > 0) - (dr < 0)
        file, rank = chess.square_file(vacated) + df, chess.square_rank(vacated) + dr
        if not (0 <= file < 8 and 0 <= rank < 8):
            continue
        end = chess.square(file, rank)
        first_beyond = end
        if end not in after.attacks(origin):
            continue
        while 0 <= file < 8 and 0 <= rank < 8:
            end = chess.square(file, rank)
            if after.piece_at(end):
                break
            file, rank = file + df, rank + dr
        if end == first_beyond and after.color_at(end) == piece.color:
            continue
        opened.append((origin, end, piece.piece_type))
    return sorted(opened)



def blocked_slider_lines(before, after, move):
    """Find stationary sliders whose previously open ray is cut by this move."""
    blocked_at = move.to_square
    if before.piece_at(blocked_at) is not None:
        return []
    blocked = []
    ranked = {}
    for origin, piece in after.piece_map().items():
        if (origin == blocked_at or piece.piece_type not in (chess.BISHOP, chess.ROOK, chess.QUEEN)
                or before.piece_at(origin) != piece or blocked_at not in before.attacks(origin)):
            continue
        df = chess.square_file(blocked_at) - chess.square_file(origin)
        dr = chess.square_rank(blocked_at) - chess.square_rank(origin)
        df = (df > 0) - (df < 0)
        dr = (dr > 0) - (dr < 0)
        file, rank = chess.square_file(blocked_at) + df, chess.square_rank(blocked_at) + dr
        if not (0 <= file < 8 and 0 <= rank < 8):
            continue
        beyond = chess.square(file, rank)
        if beyond not in before.attacks(origin):
            continue
        if after.color_at(beyond) == piece.color:
            continue
        # Every blocked slider ray needs a top-three move beyond the
        # new blocker, including queen diagonals.
        if piece.color not in ranked:
            ranked[piece.color] = (top_moves(before) if piece.color == before.turn
                                   else opponent_top_moves(before))
        distance = max(abs(chess.square_file(blocked_at) - chess.square_file(origin)),
                       abs(chess.square_rank(blocked_at) - chess.square_rank(origin)))
        def beyond_blocker(uci):
            candidate = chess.Move.from_uci(uci)
            if candidate.from_square != origin:
                return False
            f = chess.square_file(candidate.to_square) - chess.square_file(origin)
            r = chess.square_rank(candidate.to_square) - chess.square_rank(origin)
            return (f * dr == r * df and f * df + r * dr > 0
                    and max(abs(f), abs(r)) > distance)
        if not any(beyond_blocker(uci) for uci in ranked[piece.color]):
            continue
        blocked.append((origin, blocked_at, piece.piece_type, piece.color))
    return sorted(blocked)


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

def viable_capture(board, source, target, side):
    result = hypothetical_capture(board, source, target, side)
    return result if result and result["score"] >= 0 else None


def attacker_safe(board, square):
    """Reject tactical cues when the attacker can be captured for a non-loss."""
    for reply in board.legal_moves:
        if reply.to_square != square or not board.is_capture(reply):
            continue
        result = trade_line(board, reply)
        if result is None or result["score"] >= 0:
            return False
    return True


def exposed_target(board, attacker, front, back, side):
    """Can a legal move of the front piece expose a non-losing capture?"""
    if board.turn == side:
        return False
    for reply in board.legal_moves:
        if reply.from_square != front:
            continue
        b = board.copy(stack=False)
        b.push(reply)
        if b.piece_at(attacker) != board.piece_at(attacker) or b.color_at(back) != (not side):
            continue
        if viable_capture(b, attacker, back, side):
            return True
    return False


def check_fork_targets(board, attacker, side):
    """A checking fork must retain a viable target after every legal reply."""
    if not board.is_check() or attacker not in board.checkers() or board.is_checkmate():
        return []
    king = board.king(not side)
    targets = [s for s in board.attacks(attacker) if board.color_at(s) == (not side)
               and s != king]
    if not targets:
        return []
    seen = set()
    for reply in board.legal_moves:
        b = board.copy(stack=False)
        b.push(reply)
        if b.piece_at(attacker) != board.piece_at(attacker):
            return []
        viable = [s for s in targets if b.color_at(s) == (not side)
                  and viable_capture(b, attacker, s, side)]
        if not viable:
            return []
        seen.update(viable)
    return [king] + sorted(seen) if seen else []


def threat_for_move(board, side, move, legal=False):
    """Assess one hypothetical move with the same conservative filters."""
    b = board.copy(stack=False)
    b.turn = side
    b.ep_square = None
    if not b.is_valid() or b.is_check() or (not legal and move not in b.legal_moves):
        return None
    checking = b.gives_check(move)
    b.push(move)
    if checking and b.is_checkmate():
        b.pop()
        return move, b.san(move), "mate", []
    if b.is_check():
        return None
    targets = [s for s in b.attacks(move.to_square)
               if b.color_at(s) == (not side) and b.piece_type_at(s) != chess.KING]
    if len(targets) < 2:
        return None
    targets = [s for s in targets if viable_capture(b, move.to_square, s, side)]
    if len(targets) < 2 or not attacker_safe(b, move.to_square):
        return None
    b.pop()
    return move, b.san(move), "fork", sorted(targets)


def next_move_threat(board, side):
    """Find a concrete mate or sound fork if the side gets a spare move.

    This is a hypothetical threat, not a forced continuation.
    """
    b = board.copy(stack=False)
    b.turn = side
    b.ep_square = None
    if not b.is_valid() or b.is_check():
        return None
    for move in list(b.legal_moves):
        result = threat_for_move(board, side, move, legal=True)
        if result:
            return result
    return None


def previously_refuted(before, reply, defender):
    """A move already met by a non-losing capture was not newly prevented."""
    b = before.copy(stack=False)
    b.turn = not defender
    b.ep_square = None
    if not b.is_valid() or reply not in b.legal_moves:
        return False
    b.push(reply)
    for capture in b.legal_moves:
        if capture.to_square != reply.to_square or not b.is_capture(capture):
            continue
        result = trade_line(b, capture)
        if result and result["score"] > 0:
            return True
    return False


def sacrifice_in_line(before, path, evaluation):
    """Identify an offered piece in the next ply, with a winning engine line
    and a concrete mate or material recovery within four full moves.
    The engine line is illustrative, not a forced tactical proof.
    """
    if not path or not evaluation:
        return None
    side = before.turn
    cp, mate = evaluation.get("cp"), evaluation.get("mate")
    sign = 1 if side else -1
    winning = (mate is not None and mate * sign > 0) or (cp is not None and cp * sign >= 150)
    if not winning:
        return None
    b = before.copy(stack=False)
    moves = []
    for u in path[:8]:
        try:
            m = chess.Move.from_uci(u)
        except ValueError:
            break
        if m not in b.legal_moves:
            break
        moves.append((b.san(m), m))
        b.push(m)
    if len(moves) < 2:
        return None
    first, reply = moves[0][1], moves[1][1]
    offered = before.piece_at(first.from_square)
    if not offered or offered.piece_type in (chess.PAWN, chess.KING):
        return None
    def balance(board):
        return sum(VALUE[p.piece_type] * (1 if p.color == side else -1)
                   for p in board.piece_map().values())
    b = before.copy(stack=False)
    original = balance(b)
    b.push(first)
    if not b.is_capture(reply) or reply.to_square != first.to_square:
        return None
    b.push(reply)
    if balance(b) > original - 200:
        return None
    recovered = balance(b) >= original
    mate_san = None
    for san, m in moves[2:]:
        b.push(m)
        if b.is_checkmate() and b.turn != side:
            mate_san = san
            break
        recovered |= balance(b) >= original
    if not recovered and not mate_san:
        return None
    return {"reply": moves[1][0], "mate": mate_san, "recovered": recovered}


def hanging_capture(board, square):
    """Return a legal, material-winning capture with no immediate recapture."""
    piece = board.piece_at(square)
    if (not piece or piece.color == board.turn or piece.piece_type == chess.KING
            or not board.is_attacked_by(board.turn, square)):
        return None
    candidates = []
    for move in board.legal_moves:
        if move.to_square != square or not board.is_capture(move):
            continue
        after = board.copy(stack=False)
        after.push(move)
        if any(reply.to_square == square and after.is_capture(reply) for reply in after.legal_moves):
            continue
        result = trade_line(board, move)
        if result and result["score"] > 0:
            candidates.append((result["score"], move))
    return max(candidates, key=lambda item: item[0])[1] if candidates else None


def insight_tone(text, arrows):
    """Classify the consequence from the mover's perspective for transitions."""
    if any(a["kind"] in ("lost_control", "hanging") for a in arrows):
        return "negative"
    if any(word in text.lower() for word in ("no longer controls", "is hanging", "loses control")):
        return "negative"
    if any(a["kind"] in ("attack", "defend", "prevent", "control", "trade_gain", "sacrifice")
           for a in arrows) or any(word in text.lower() for word in ("attacks ", "protects ", "forks ", "prevents ")):
        return "positive"
    return "neutral"


def move_step(before, move, frames, section, prefix, trade_seen, brilliant=None, line_ply=0):
    side = before.turn
    src, dst = move.from_square, move.to_square
    piece = before.piece_at(src)
    san = before.san(move)
    after = before.copy(stack=False)
    after.push(move)
    name = color_name(side).capitalize()
    actual = section == "played" and len(frames) == 1
    if actual:
        start = (f"{name} played {san}, moving the {chess.piece_name(piece.piece_type)} "
                 f"from {chess.square_name(src)} to {chess.square_name(dst)}")
    else:
        start = (f"{move_intro(name, san, line_ply)}, the {chess.piece_name(piece.piece_type)} moves "
                 f"from {chess.square_name(src)} to {chess.square_name(dst)}")
    if before.is_capture(move):
        victim = chess.PAWN if before.is_en_passant(move) else before.piece_type_at(dst)
        start += f" and captures the {chess.piece_name(victim)}" if not actual else f" and capturing the {chess.piece_name(victim)}"
    start += "."
    sacrifice = brilliant
    parts = [{"text": start, "squares": [chess.square_name(src), chess.square_name(dst)],
              "arrows": [cue(src, dst, "sacrifice" if sacrifice else "move")]}]
    def add(text, squares, arrows, markers=None):
        part = {"text": text, "squares": list(dict.fromkeys(chess.square_name(s) for s in squares)),
                "arrows": arrows, "tone": insight_tone(text, arrows)}
        if markers:
            part["markers"] = [{"square": chess.square_name(s), "kind": kind} for s, kind in markers]
        parts.append(part)
    if sacrifice:
        outcome = (f"can finish with {sacrifice['mate']}" if sacrifice["mate"]
                   else "recovers the material later")
        add(f"{color_name(not side).capitalize()} can take the {chess.piece_name(piece.piece_type)} "
            f"with {sacrifice['reply']}, but {name} {outcome}.",
            [src, dst], [cue(src, dst, "sacrifice")])
    if after.is_check():
        king = after.king(not side)
        checkers = list(after.checkers())
        if after.is_checkmate():
            add("This delivers checkmate.", checkers + [king], [cue(s, king, "attack") for s in checkers])
        else:
            safe_checkers = [s for s in checkers if not any(
                (r is None or r["score"] >= 0) for r in
                (trade_line(after, m) for m in after.legal_moves if m.to_square == s and after.is_capture(m)))]
            add("This gives check to the king.", safe_checkers + [king] if safe_checkers else [],
                [cue(s, king, "attack") for s in safe_checkers])
            for checker in safe_checkers:
                targets = check_fork_targets(after, checker, side)
                if targets:
                    add(f"The checking piece forks {names([piece_name(after, s) for s in targets])}.",
                        [checker] + targets, [cue(checker, s, "attack") for s in targets],
                        [(checker, "fork")])

    opened = opened_slider_lines(before, after, move)
    if opened:
        sliders = [f"the {chess.piece_name(kind)} on {chess.square_name(origin)}"
                   for origin, _, kind in opened]
        add(f"The move opens {'a line' if len(sliders) == 1 else 'lines'} for {names(sliders)}.",
            [], [cue(origin, end, "control") for origin, end, _ in opened])
    # Knights do not slide through blockers. A vacated friendly square can
    # nevertheless become a useful destination, if the move ranks in the top three
    # after the other side passes.
    if after.piece_at(src) is None and before.color_at(src) == side and not after.is_check():
        candidates = [chess.Move(square, src) for square in after.pieces(chess.KNIGHT, side)
                      if src in after.attacks(square) and before.piece_at(square) == after.piece_at(square)]
        if candidates:
            passed = after.copy(stack=False)
            passed.push(chess.Move.null())
            ranked_next = opponent_top_moves(after)
            useful = [m for m in candidates if m in passed.legal_moves and m.uci() in ranked_next]
            if useful:
                knights = [f"the knight on {chess.square_name(m.from_square)}" for m in useful]
                add(f"The move opens {chess.square_name(src)} for {names(knights)}.",
                    [src] + [m.from_square for m in useful],
                    [cue(m.from_square, src, "control") for m in useful])
    ranked = None
    def top_replies():
        nonlocal ranked
        if ranked is None:
            ranked = opponent_top_moves(before)
        return ranked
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
        subject = "It" if origin == dst else f"The {chess.piece_name(own.piece_type)} on {chess.square_name(origin)}"
        friends = [s for s in sorted(added) if after.color_at(s) == side and
                   after.piece_type_at(s) != chess.KING and s in threatened]
        if friends:
            add(f"{subject} protects {names([piece_name(after,s) for s in friends])} under attack.",
                [origin] + friends, [cue(origin, s, "defend") for s in friends])
        enemies = [s for s in sorted(added) if after.color_at(s) == (not side) and
                   after.piece_type_at(s) != chess.KING]
        viable = {target: viable_capture(after, origin, target, side) for target in enemies}
        viable = {target: result for target, result in viable.items() if result}
        # A fork is useful only when the attacker cannot be taken for an
        # equal or better exchange. Unknown exchanges are treated conservatively.
        take_attacker = [m for m in legal_replies if m.to_square == origin and after.is_capture(m)]
        unsafe = bool(viable) and any((result is None or result["score"] >= 0)
                     for result in (trade_line(after, m) for m in take_attacker))
        if len(viable) >= 2 and not unsafe:
            targets = sorted(viable)
            add(f"{subject} forks {names([piece_name(after, s) for s in targets])}.",
                [origin] + targets, [cue(origin, s, "attack") for s in targets], [(origin, "fork")])
        for target, trade in viable.items():
            if unsafe:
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
                # This capture was evaluated with the mover given a later
                # turn. The opponent is actually to move now; never narrate
                # that hypothetical capture as the immediate reply.
                first_side, first_san, _, _, _ = captures[0]
                text = (f"{subject} attacks {piece_name(after, target)}. "
                        f"If {first_side} gets another turn to play {first_san}")
                for i, (turn, san_move, _, _, _) in enumerate(captures[1:]):
                    text += (f", {turn} can reply with {san_move}" if i == 0
                             else f", then {turn} can play {san_move}")
                text += f", leaving {exchange_result(trade['score'], side)}."
                add(text, [sq for _, _, a, z, _ in captures for sq in (a, z)],
                    [cue(a, z, k, j+1) for j, (_, _, a, z, k) in enumerate(captures)])
            elif len(viable) < 2:
                add(f"{subject} attacks {piece_name(after,target)}.",
                    [origin, target], [cue(origin, target, "attack")])
        new_control = added - old
        controlled = sorted(s for s in new_control if s != src and s in reachable and not after.piece_at(s))
        if controlled:
            # Only mention a prevention when a legal White/Black move can be
            # met by a legal, non-losing capture in the resulting position.
            prevention = {}
            for reply in legal_replies:
                if reply.to_square not in controlled or reply.uci() not in top_replies():
                    continue
                b = after.copy(stack=False)
                b.push(reply)
                takes = [m for m in b.legal_moves if m.from_square == origin
                         and m.to_square == reply.to_square and b.is_capture(m)]
                if not takes or previously_refuted(before, reply, side):
                    continue
                assessment = trade_line(b, takes[0])
                if assessment and assessment["score"] >= 0:
                    prevention[reply.to_square] = (reply, after.san(reply), assessment)
            if prevention:
                singles = []
                multiples = []
                for target, (reply, san_reply, assessment) in sorted(prevention.items()):
                    b = after.copy(stack=False)
                    b.push(reply)
                    captures = []
                    for uci in assessment["moves"]:
                        capture = chess.Move.from_uci(uci)
                        if capture not in b.legal_moves:
                            break
                        captures.append((color_name(b.turn).capitalize(), b.san(capture), capture))
                        b.push(capture)
                    final = state_key(b)
                    if not captures or final in trade_seen:
                        continue
                    trade_seen.add(final)
                    entry = (reply, san_reply, assessment, captures)
                    (singles if len(captures) == 1 else multiples).append(entry)
                # Group alternatives only when the same pieces execute the
                # same sequence of captures. A positive reply prevents a
                # move; an equal reply is an exchange, not a prevention.
                groups = {}
                for reply, san_reply, assessment, captures in singles + multiples:
                    signature = (reply.from_square, assessment["score"] == 0,
                                 tuple(c.from_square for _, _, c in captures))
                    groups.setdefault(signature, []).append((reply, san_reply, assessment, captures))
                def alternatives(items):
                    if len(items) < 2:
                        return items[0]
                    return ", ".join(items[:-1]) + " or " + items[-1]
                for (_, even, sources), options in groups.items():
                    reply_names = [entry[1] for entry in options]
                    mover = color_name(not side).capitalize()
                    responder = color_name(side).capitalize()
                    if even:
                        text = f"If {mover} plays {alternatives(reply_names)}, {responder} can take with "
                    else:
                        connector = ("because", "as", "since")[(sum(map(ord, san)) + origin) % 3]
                        text = f"{subject} prevents {alternatives(reply_names)} {connector} it can take with "
                    text += alternatives([entry[3][0][1] for entry in options])
                    for k in range(1, len(sources)):
                        turn = options[0][3][k][0]
                        text += f". {turn} can recapture with " + alternatives([entry[3][k][1] for entry in options])
                    if even:
                        text += ", leaving an even exchange"
                    elif len(sources) > 1:
                        text += f", leaving {exchange_result(options[0][2]['score'], side)}"
                    squares, arrows = [origin], []
                    for j, (reply, _, assessment, captures) in enumerate(options):
                        label = chr(ord("a") + j) if len(options) > 1 and len(sources) == 1 else None
                        squares.extend([reply.from_square, reply.to_square])
                        arrows.append(cue(reply.from_square, reply.to_square, "move", label if len(sources) == 1 else 1))
                        for k, (_, _, capture) in enumerate(captures):
                            squares.extend([capture.from_square, capture.to_square])
                            kind = "trade_even" if even else "trade_gain" if k % 2 == 0 else "trade_reply"
                            arrows.append(cue(capture.from_square, capture.to_square, kind,
                                              label if len(sources) == 1 else k + 2))
                    add(text + ".", squares, arrows)
        if origin == dst:
            lost = sorted(s for s in old - now if s in reachable and s != src and not after.piece_at(s))
            if lost:
                relevant = {chess.Move.from_uci(uci).to_square for uci in top_replies()}
                lost = [square for square in lost if square in relevant]
            if lost:
                add(f"From its new square, the piece no longer controls {names([chess.square_name(s) for s in lost[:4]])}.",
                    lost[:4], [cue(src, s, "lost_control") for s in lost[:4] if s != src])
    # Include newly exposed pieces, including stationary pieces uncovered by
    # the move. A hanging piece must be legally capturable without a recapture.
    prior = before.copy(stack=False)
    prior.turn = not side
    prior.ep_square = None
    for target, friendly in sorted(after.piece_map().items()):
        if friendly.color != side or friendly.piece_type == chess.KING:
            continue
        capture = hanging_capture(after, target)
        if not capture:
            continue
        old_square = src if target == dst else target
        if (prior.is_valid() and prior.piece_at(old_square) == friendly
                and hanging_capture(prior, old_square)):
            continue
        # The moved-piece capture is already covered below; mark that
        # explanation as hanging there to avoid repeating it.
        if target == dst:
            continue
        opponent = color_name(not side).capitalize()
        add(f"The {chess.piece_name(friendly.piece_type)} on {chess.square_name(target)} is hanging. "
            f"{opponent} can take it with {after.san(capture)}.",
            [capture.from_square, target], [cue(capture.from_square, target, "hanging")])
    blocked = blocked_slider_lines(before, after, move)
    if blocked:
        sliders = [f"the {color_name(color)} {chess.piece_name(kind)} on {chess.square_name(origin)}"
                   for origin, _, kind, color in blocked]
        if len(blocked) == 1:
            origin, target, _, _ = blocked[0]
            diagonal = (chess.square_file(origin) != chess.square_file(target)
                        and chess.square_rank(origin) != chess.square_rank(target))
            line = "diagonal" if diagonal else "file" if chess.square_file(origin) == chess.square_file(target) else "rank"
            text = f"The move blocks the {line} for {sliders[0]}."
        else:
            text = f"The move blocks lines for {names(sliders)}."
        add(text, [], [cue(origin, target, "control") for origin, target, _, _ in blocked])
    old_motifs = {(m["kind"], m["attacker"]["square"], m["front"]["square"], m["behind"]["square"])
                  for m in ray_motifs(before)}
    for motif in ray_motifs(after):
        a, f, back = (motif[k]["square"] for k in ("attacker", "front", "behind"))
        signature = (motif["kind"], a, f, back)
        if not influence_allowed(after, chess.parse_square(a), chess.parse_square(f)):
            continue
        if motif["attacker"]["colour"] != color_name(side) or signature in old_motifs:
            continue
        if not attacker_safe(after, chess.parse_square(a)):
            continue
        aa, ff, bb = map(chess.parse_square, (a, f, back))
        if motif["kind"] == "absolute_pin":
            if not viable_capture(after, aa, ff, side):
                continue
            text = f"The piece on {f} is pinned to the king on {back} by the piece on {a}."
        elif motif["kind"] == "skewer_candidate":
            if not exposed_target(after, aa, ff, bb, side):
                continue
            text = f"The piece on {f} stands in front of {back} on the attack from {a}, a possible skewer."
        else:
            if not exposed_target(after, aa, ff, bb, side):
                continue
            text = f"The piece on {f} shields the piece on {back} from the line on {a}, a relative pin candidate."
        marker = "skewer" if motif["kind"] == "skewer_candidate" else "pin"
        add(text, [aa, ff, bb], [cue(aa, ff, "attack")], [(ff, marker)])
    # Show a concrete future threat separately from an existing attack.
    # A mate threat is hypothetical: the opponent still has a move.
    threat = next_move_threat(after, side)
    previous_threat = threat_for_move(before, side, threat[0]) if threat else None
    if threat and previous_threat != threat:
        candidate, notation, kind, targets = threat
        if kind == "mate":
            text = f"If {name} gets another move, {notation} would be checkmate."
            markers = []
        else:
            # Describe targets in the position after the hypothetical move.
            future = after.copy(stack=False)
            future.turn = side
            future.ep_square = None
            future.push(candidate)
            text = f"If {name} gets another move, {notation} would fork {names([piece_name(future, s) for s in targets])}."
            markers = [(candidate.to_square, "fork")]
        add(text, [candidate.from_square, candidate.to_square] + targets,
            [cue(candidate.from_square, candidate.to_square, "threat")], markers)
    if dst in threatened and piece.piece_type != chess.KING:
        replies = [m for m in legal_replies if m.to_square == dst and after.is_capture(m)]
        checked = [(reply, trade_line(after, reply)) for reply in replies]
        winning = [(reply, result) for reply, result in checked if result and result["score"] >= 0]
        if winning:
            # Prefer the strongest checked exchange, then the lower-value
            # attacker. A legal king capture is a reply, never a recommendation
            # for the side that just moved.
            reply, result = max(winning, key=lambda item: (
                item[1]["score"], -VALUE.get(after.piece_type_at(item[0].from_square), 0)))
            b = after.copy(stack=False)
            sequence = []
            for uci in result["moves"]:
                m = chess.Move.from_uci(uci)
                if m not in b.legal_moves:
                    break
                mover = color_name(b.turn).capitalize()
                source_piece = chess.piece_name(b.piece_type_at(m.from_square))
                sequence.append((mover, b.san(m), source_piece, m.from_square, m.to_square))
                b.push(m)
            final = state_key(b)
            if final not in trade_seen:
                trade_seen.add(final)
                starts_exchange = before.is_capture(move) and len(sequence) >= 1
                net = result["score"] - (capture_value(before, move) if starts_exchange else 0)
                beneficiary = color_name(not side if net > 0 else side).capitalize()
                if starts_exchange:
                    # Keep the conditional after the initial move grammatical.
                    text = exchange_sentences(
                        [(mover, notation) for mover, notation, _, _, _ in sequence], -net, side)
                elif len(sequence) == 1:
                    text = f"If {sequence[0][0]} plays {sequence[0][1]}, {sequence[0][0]} wins material."
                else:
                    text = exchange_sentences([(mover, notation) for mover, notation, _, _, _ in sequence],
                                              -net, side)
                hanging = hanging_capture(after, dst)
                if hanging and hanging == reply:
                    text = (f"The {chess.piece_name(piece.piece_type)} on {chess.square_name(dst)} is hanging. "
                            f"{color_name(not side).capitalize()} wins material with {after.san(reply)}.")
                arrows = [cue(src, dst, "sacrifice" if sacrifice else "move", 1 if starts_exchange else None)]
                squares = [src, dst]
                for i, (_, _, _, source, target) in enumerate(sequence):
                    mover_side = (not side) if i % 2 == 0 else side
                    kind = ("hanging" if hanging and i == 0 and hanging == reply else
                            "attack" if len(sequence) == 1 and not starts_exchange else
                            "trade_even" if net == 0 else
                            "trade_gain" if mover_side == (not side if net > 0 else side) else "trade_reply")
                    squares.extend([source, target])
                    label = i+2 if starts_exchange else i+1 if len(sequence) > 1 else None
                    arrows.append(cue(source, target, kind, label))
                add(text, squares, arrows)
        elif checked and all(result is not None for _, result in checked):
            add(f"The moved piece is attacked, but {color_name(not side).capitalize()} cannot gain material by capturing it.",
                [dst], [])
        elif replies:
            reply = replies[0]
            kind = chess.piece_name(after.piece_type_at(reply.from_square))
            add(f"{color_name(not side).capitalize()} can capture the {chess.piece_name(piece.piece_type)} with {after.san(reply)} using the {kind}. The exchange outcome is uncertain.",
                [reply.from_square, dst], [cue(reply.from_square, dst, "attack")])
    # Present the first consequence together with the move and both cues.
    # This keeps the orange move arrow and its first tactical arrow in sync.
    if len(parts) > 1:
        first = parts[1]
        verbs = ("attacks ", "protects ", "forks ", "prevents ")
        verb = next((v for v in verbs if first["text"].startswith("It " + v)), None)
        if first["text"].startswith(("The move opens a line for ", "The move opens lines for ")):
            detail = first["text"].replace("The move opens ", "", 1)
            opening = (f"{name} played {san}, opening " + detail if actual else
                       f"{move_intro(name, san, line_ply)}, opening " + detail)
            parts[0] = {"text": opening, "squares": list(dict.fromkeys(parts[0]["squares"] + first["squares"])),
                        "arrows": parts[0]["arrows"] + first["arrows"]}
            parts[0]["tone"] = first.get("tone", "positive")
            parts.pop(1)
        elif first["text"].startswith(("The move blocks the ", "The move blocks lines for ")):
            detail = first["text"].replace("The move blocks ", "", 1)
            opening = (f"{name} played {san}, blocking " + detail if actual else
                       f"{move_intro(name, san, line_ply)}, blocking " + detail)
            parts[0] = {"text": opening, "squares": list(dict.fromkeys(parts[0]["squares"] + first["squares"])),
                        "arrows": parts[0]["arrows"] + first["arrows"]}
            parts[0]["tone"] = first.get("tone", "neutral")
            parts.pop(1)
        elif verb:
            detail = first["text"][3:]
            if actual:
                gerund = {"attacks ": "attacking ", "protects ": "protecting ", "forks ": "forking ", "prevents ": "preventing "}[verb]
                opening = f"{name} played {san}, " + gerund + detail[len(verb):]
            else:
                opening = f"{move_intro(name, san, line_ply)}, the {chess.piece_name(piece.piece_type)} " + detail
            parts[0] = {"text": opening, "squares": list(dict.fromkeys(parts[0]["squares"] + first["squares"])),
                        "arrows": parts[0]["arrows"] + first["arrows"]}
            parts[0]["tone"] = first.get("tone", "positive")
            if first.get("markers"):
                parts[0]["markers"] = first["markers"]
            parts.pop(1)
    for i, part in enumerate(parts):
        if i and part["text"].startswith("The move blocks "):
            previous = parts[i-1]
            tone = previous.get("tone") or insight_tone(previous["text"], previous["arrows"])
            if tone == "positive":
                part["text"] = "But the move blocks " + part["text"][len("The move blocks "):]
            elif tone == "negative":
                part["text"] = "Also the move blocks " + part["text"][len("The move blocks "):]
    for part in parts[1:]:
        if part["text"].startswith("If "):
            part["text"] = "Then, if " + part["text"][3:].replace(" plays ", " responds with ", 1)
    return {"type": "move", "section": section, "frames": frames, "parts": parts,
            "text": " ".join(p["text"] for p in parts)}

def find_brilliant(root, path, evaluation):
    """Find a sound piece offer by the original mover within eight plies."""
    board = root.copy(stack=False)
    for index, uci in enumerate(path[:8]):
        try:
            move = chess.Move.from_uci(uci)
        except ValueError:
            break
        if move not in board.legal_moves:
            break
        if board.turn == root.turn:
            evidence = sacrifice_in_line(board, path[index:8], evaluation)
            if evidence:
                return index, evidence
        board.push(move)
    return None


def reply_choices(lines, limit=1):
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
    evaluations = {}
    for i, reply in enumerate(reply_choices(move.after_lines or [], 1)):
        paths.append(("played", f"played reply line {i+1}", [move.uci] + (reply.get("uci") or [])[:7]))
        evaluations[tuple(paths[-1][2])] = reply
    if not paths:
        paths.append(("played", "played move", [move.uci]))
    standout = move.label.lower() in {"great","brilliant","tricky"}
    if not standout:
        for i, line in enumerate([l for l in (move.lines or [])
                                  if l.get("uci") and l["uci"][0] != move.uci][:1]):
            paths.append(("alternative", f"alternative line {i+1}", line["uci"][:8]))
            evaluations[tuple(paths[-1][2])] = line
    # A Brilliant line is a separate replay from the original position.
    # Only the played and alternate engine lines can nominate it.
    brilliant = None
    for _, _, path in paths:
        evidence = find_brilliant(root, path, evaluations.get(tuple(path)))
        if evidence:
            brilliant = (path, evidence)
            break
    if brilliant:
        paths.append(("brilliant", "brilliant line", brilliant[0]))
    covered = {path[0] for _, _, path in paths if path}
    for label, path in human_lines:
        if path and path[0] not in covered:
            paths.append(("human", label, path[:8]))
            covered.add(path[0])
    steps, seen, trade_seen, previous = [], {}, set(), []
    for section, title, path in paths:
        line_start = len(steps)
        common = 0
        while section != "brilliant" and common < min(len(previous), len(path)) and previous[common] == path[common]:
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
        heading = ("Move analysis" if section == "played" and not steps else
                   title.replace("played reply", "Played").replace("alternative", "Alternate").capitalize())
        if section == "human":
            heading = "Your ELO line" if "your rating" in title else "Grand master line"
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
            intro = ("Let's look at what you should have played." if section == "alternative"
                     else "Let's look at the " + heading.lower() + ".")
            steps.append({"type": "breather", "heading": heading, "frames": list(frames), "undo": undo,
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
            if key in seen and section != "brilliant":
                steps.append({"type": "reference", "heading": heading, "frames": frames, "parts": [],
                              "text": f"This is the same position as step {seen[key]}."})
            else:
                highlight = (brilliant[1][1] if section == "brilliant" and brilliant
                             and len(frames)-1 == brilliant[1][0] else None)
                step = move_step(b, candidate, frames, section, root.turn,
                                 set() if section == "brilliant" else trade_seen, highlight,
                                 line_ply=len(frames)-1)
                step["heading"] = "Move analysis" if section == "played" and len(frames) == 1 else heading
                steps.append(step)
                seen.setdefault(key, len(steps))
            steps[-1]["line"] = full_line
            b = next_board
        line_steps = [step for step in steps[line_start:] if step["type"] in ("move", "reference")]
        line_heading = "Move analysis" if section == "played" else heading
        for number, step in enumerate(line_steps, 1):
            step.update(heading=line_heading, line_step=number, line_total=len(line_steps))
        previous = path[:len(frames)]
    steps.append({"type": "end", "heading": "Review complete", "frames": list(frames) if paths else [], "parts": [], "text":
                  "You are good to go. If you have more questions, ask in coach chat."})
    return steps


def exploration_lesson(before, uci, label):
    # Explorations and self-analysis explain every legal move in a single step.
    board = chess.Board(before)
    move = chess.Move.from_uci(uci)
    if move not in board.legal_moves:
        return []
    after = board.copy(stack=False)
    f = frame(after, move)
    return [move_step(board, move, [f], "played", board.turn, set())]


def quick_lesson(before, uci):
    # Explain the current move with the same board evidence as a learner move,
    # without constructing played, alternate, human or Brilliant continuations.
    board = chess.Board(before)
    move = chess.Move.from_uci(uci)
    if move not in board.legal_moves:
        return []
    after = board.copy(stack=False)
    f = frame(after, move)
    step = move_step(board, move, [f], "played", board.turn, set())
    step["section"] = "opponent"
    step["heading"] = "Move analysis"
    return [step]
