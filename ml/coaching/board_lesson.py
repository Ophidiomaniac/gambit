"""Move-sized, replayable board lessons. All claims originate in legal board states."""
import chess
import re
import zlib
from ml.coaching.board_phrases import NARRATION, narrate, capture_followups, vary_adjacent_recaptures
from ml.coaching.piece_activity import advance_unmoved
from ml.coaching.positional_themes import positional_themes
from ml.coaching.prevention_engine import opponent_top_moves, top_moves, best_move
from ml.coaching.board_tactics import ray_motifs
from ml.coaching.board_insights import (
    VALUE, color_name, piece_name, names, influence_allowed, defense_survives,
)

_DUPLICATE_ARTICLE = re.compile(r"\b(the)(?:\s+the)+\b", re.IGNORECASE)


def normalize_coach_data(value):
    """Repair duplicated articles in both newly generated and saved coach text."""
    if isinstance(value, list):
        return [normalize_coach_data(item) for item in value]
    if isinstance(value, dict):
        return {key: (_DUPLICATE_ARTICLE.sub(r"\1", item)
                      if key == "text" and isinstance(item, str) else normalize_coach_data(item))
                for key, item in value.items()}
    return value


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
    intro = narrate("hypothetical", side=first_side, san=first_san)
    if len(moves) == 1:
        return intro + ", the result is " + exchange_result(score, side) + "."
    second_side, second_san = moves[1]
    text = intro + ", " + narrate("capture_reply", side=second_side, san=second_san)
    if len(moves) == 2:
        return text + ", leaving " + exchange_result(score, side) + "."
    return text + ". " + capture_followups(moves[2:], exchange_result(score, side))


def move_intro(name, san, line_ply):
    return narrate("hypothetical", line_ply, side=name, san=san)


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


def preferred_move(board, line=()):
    """Use the saved Stockfish PV when available, otherwise ask Stockfish."""
    if line:
        try:
            move = chess.Move.from_uci(line[0])
            if move in board.legal_moves:
                return move
        except (ValueError, TypeError):
            pass
    return best_move(board)


def narrated_trade(board, first, line=(), max_plies=8):
    """Follow only engine-selected captures. A quiet best reply ends the trade.

    The first capture may be a hypothetical move in a passed-turn position.
    No material-search tie breaker is used to invent the following replies.
    """
    if first not in board.legal_moves or not board.is_capture(first):
        return None
    if preferred_move(board, line) != first:
        return None
    b = board.copy(stack=False)
    side = b.turn
    score = 0
    moves = []
    remaining = list(line)
    move = first
    for _ in range(max_plies):
        if move not in b.legal_moves or not b.is_capture(move):
            break
        score += (1 if b.turn == side else -1) * capture_value(b, move)
        moves.append(move.uci())
        b.push(move)
        if remaining and remaining[0] == move.uci():
            remaining.pop(0)
        else:
            remaining = []
        if b.is_game_over():
            break
        move = preferred_move(b, remaining)
        if move is None:
            # An unknown continuation cannot establish the exchange result.
            return None
        if not b.is_capture(move):
            break
    else:
        return None
    return {"score": score, "moves": moves}


def hypothetical_narrated_trade(board, source, target, side):
    b = board.copy(stack=False)
    b.turn = side
    b.ep_square = None
    if not b.is_valid():
        return None
    options = [m for m in b.legal_moves if m.from_square == source and m.to_square == target and b.is_capture(m)]
    return narrated_trade(b, options[0]) if options else None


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
               and board.piece_type_at(s) in (chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN)]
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


def escaped_attack(before, after, move):
    """Find a meaningful existing attack that this move escapes."""
    side, source, destination = before.turn, move.from_square, move.to_square
    if before.is_castling(move) or move.promotion:
        return None
    motifs = ray_motifs(before)
    candidates = []
    for attacker in before.attackers(not side, source):
        # Capturing the attacker removes the threat rather than escaping it.
        if before.is_capture(move) and move.to_square == attacker:
            continue
        if not viable_capture(before, attacker, source, not side):
            continue
        if (after.piece_at(attacker) == before.piece_at(attacker)
                and viable_capture(after, attacker, destination, not side)):
            continue
        kind = "attack"
        for motif in motifs:
            if (motif["attacker"]["square"] != chess.square_name(attacker)
                    or motif["front"]["square"] != chess.square_name(source)):
                continue
            behind = chess.parse_square(motif["behind"]["square"])
            if motif["kind"] == "absolute_pin" or (
                    motif["kind"] == "relative_pin_candidate"
                    and exposed_target(before, attacker, source, behind, not side)):
                kind = "pin"
            elif (motif["kind"] == "skewer_candidate"
                  and exposed_target(before, attacker, source, behind, not side)):
                kind = "skewer"
        targets = [sq for sq in before.attacks(attacker)
                   if before.color_at(sq) == side and before.piece_type_at(sq) in
                   (chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN, chess.KING)]
        if kind == "attack" and source in targets and attacker_safe(before, attacker):
            sound = [sq for sq in targets if before.piece_type_at(sq) == chess.KING
                     or viable_capture(before, attacker, sq, not side)]
            if len(sound) >= 2:
                kind = "fork"
        priority = {"pin": 0, "skewer": 1, "fork": 2, "attack": 3}
        candidates.append((priority[kind], kind, attacker))
    if not candidates:
        return None
    candidates.sort()
    _, kind, attacker = candidates[0]
    return kind, attacker


def fork_details(boards, attacker, targets, side):
    """Describe legal recaptures and non-losing exchanges for fork targets.

    For a checking fork, boards are the legal responses to the check.
    A target must still be present and capturable in a resulting position.
    """
    details = []
    for target in targets:
        options = []
        for board in boards:
            victim = board.piece_at(target)
            if (not victim or victim.color == side or victim.piece_type not in
                    (chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN)):
                continue
            result = viable_capture(board, attacker, target, side)
            if not result:
                continue
            after_capture = board.copy(stack=False)
            after_capture.turn = side
            after_capture.ep_square = None
            capture = chess.Move.from_uci(result["moves"][0])
            if capture not in after_capture.legal_moves:
                continue
            after_capture.push(capture)
            defenders = sorted({m.from_square for m in after_capture.legal_moves
                                if m.to_square == target and after_capture.is_capture(m)})
            labels = [piece_name(after_capture, sq) for sq in defenders]
            protection = ("is protected by " + names(labels) if labels else "has no defenders")
            outcome = exchange_result(result["score"], side)
            sentence = (f"The {chess.piece_name(victim.piece_type)} on {chess.square_name(target)} "
                        f"{protection}; taking it gives {outcome}.")
            options.append((result["score"], sentence))
        if options:
            details.append((target, min(options, key=lambda x: x[0])[1]))
    return details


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
    move = best_move(board)
    if not move or move.to_square != square or not board.is_capture(move):
        return None
    after = board.copy(stack=False)
    after.push(move)
    if any(reply.to_square == square and after.is_capture(reply) for reply in after.legal_moves):
        return None
    result = narrated_trade(board, move, [move.uci()])
    return move if result and result["score"] > 0 else None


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


def move_step(before, move, frames, section, prefix, trade_seen, brilliant=None, line_ply=0, unmoved=None, engine_line=()):
    side = before.turn
    src, dst = move.from_square, move.to_square
    piece = before.piece_at(src)
    san = before.san(move)
    after = before.copy(stack=False)
    after.push(move)
    name = color_name(side).capitalize()
    actual = section == "played" and len(frames) == 1
    start = f"{name} played {san}" if actual else move_intro(name, san, line_ply)
    victim = None
    en_passant = before.is_en_passant(move)
    if before.is_capture(move):
        victim = chess.PAWN if en_passant else before.piece_type_at(dst)
        if en_passant:
            captured_square = dst + (-8 if side == chess.WHITE else 8)
            start += (f", capturing the pawn on {chess.square_name(captured_square)} en passant" if actual else
                      f", it captures the pawn on {chess.square_name(captured_square)} en passant")
        else:
            start += (f", capturing the {chess.piece_name(victim)}" if actual else
                      f", it captures the {chess.piece_name(victim)}")
    if move.promotion:
        separator = " and " if victim else ", "
        start += f"{separator}promoting the pawn to a {chess.piece_name(move.promotion)}"
    escaped = escaped_attack(before, after, move)
    squares = [chess.square_name(src), chess.square_name(dst)]
    if en_passant:
        squares.append(chess.square_name(captured_square))
    move_arrows = [cue(src, dst, "sacrifice" if brilliant else "move")]
    if escaped:
        kind, attacker = escaped
        attacker_name = piece_name(before, attacker)
        if kind == "attack" and before.piece_type_at(attacker) == chess.KING:
            if actual and victim:
                start += f" and escaping the {color_name(not side)} king's attack"
            elif actual:
                start += f", escaping the {color_name(not side)} king's attack"
            else:
                start += f", the {chess.piece_name(piece.piece_type)} escapes the {color_name(not side)} king's attack"
        else:
            start += (f", escaping the {kind} by {attacker_name}" if actual else
                      f", the {chess.piece_name(piece.piece_type)} escapes the {kind} by {attacker_name}")
        squares.append(chess.square_name(attacker))
        move_arrows.append(cue(attacker, src, "attack"))
    start += "."
    sacrifice = brilliant
    parts = [{"text": start, "squares": squares, "arrows": move_arrows}]
    variants = {}
    canonical_phrases = {}
    phrase_seed = zlib.crc32(before.fen().encode("utf-8"))
    def word(kind, **values):
        index = variants.get(kind, phrase_seed % len(NARRATION[kind]))
        variants[kind] = index + 1
        text = narrate(kind, index, **values)
        text = text[:1].upper() + text[1:]
        canonical = narrate(kind, 0, **values)
        canonical_phrases[text.rstrip(".")] = canonical.rstrip(".")
        return text
    def add(text, squares, arrows, markers=None, tone=None):
        part = {"text": text, "squares": list(dict.fromkeys(chess.square_name(s) for s in squares)),
                "arrows": arrows, "tone": tone or insight_tone(text, arrows)}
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
            add("This delivers checkmate.", checkers + [king], [cue(s, king, "checkmate") for s in checkers])
        else:
            safe_checkers = [s for s in checkers if not any(
                (r is None or r["score"] >= 0) for r in
                (trade_line(after, m) for m in after.legal_moves if m.to_square == s and after.is_capture(m)))]
            # SAN already includes "+" and speech reads it as "check".
            # Keep the king's visual cue with the move without repeating it.
            if safe_checkers:
                squares.extend([*map(chess.square_name, safe_checkers), chess.square_name(king)])
                move_arrows.extend(cue(s, king, "attack") for s in safe_checkers)
            for checker in safe_checkers:
                targets = check_fork_targets(after, checker, side)
                if targets:
                    replies = []
                    for response in after.legal_moves:
                        position = after.copy(stack=False)
                        position.push(response)
                        if position.piece_at(checker) == after.piece_at(checker):
                            replies.append(position)
                    details = fork_details(replies, checker, [s for s in targets if s != king], side)
                    if details:
                        fork_targets = [king] + [s for s, _ in details]
                        text = (f"The checking piece forks {names([piece_name(after, s) for s in fork_targets])}. "
                                "After the check is answered, " + " ".join(t for _, t in details))
                        add(text, [checker] + fork_targets,
                            [cue(checker, s, "attack") for s in fork_targets], [(checker, "fork")])

    opened = opened_slider_lines(before, after, move)
    if opened:
        sliders = [f"the {chess.piece_name(kind)} on {chess.square_name(origin)}"
                   for origin, _, kind in opened]
        add(word("open_line", lines="a line" if len(sliders) == 1 else "lines", sliders=names(sliders)),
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
                add(word("open_square", square=chess.square_name(src), knights=names(knights)),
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
    defense_reported = set()
    for origin, own in sorted(after.piece_map().items()):
        if own.color != side:
            continue
        old_origin = src if origin == dst else origin
        old_piece = before.piece_at(old_origin)
        old = set(before.attacks(old_origin)) if old_piece == own else set()
        # The vacated square is never a useful new influence target for this
        # move. In particular, a retreating knight still attacks its origin.
        now = {s for s in after.attacks(origin) if s != src and influence_allowed(after, origin, s)}
        added = now if origin == dst else now - old
        if origin == dst and before.is_castling(move):
            added = now
        subject = "It" if origin == dst else f"The {chess.piece_name(own.piece_type)} on {chess.square_name(origin)}"
        def capture_score(position, capture):
            result = trade_line(position, capture)
            return result["score"] if result else None
        friends = [s for s in sorted(added) if after.color_at(s) == side and
                   after.piece_type_at(s) != chess.KING and s in threatened and s not in defense_reported]
        for target in friends:
            defenders = [sq for sq in after.attackers(side, target)
                         if defense_survives(after, sq, target, side, capture_score)]
            if origin not in defenders:
                continue
            defense_reported.add(target)
            labels = [piece_name(after, sq) for sq in defenders]
            add(word("defend", target=piece_name(after, target), defenders=names(labels)),
                [target] + defenders, [cue(sq, target, "defend") for sq in defenders])
        enemies = [s for s in sorted(added) if after.color_at(s) == (not side) and
                   after.piece_type_at(s) != chess.KING]
        viable = {target: viable_capture(after, origin, target, side) for target in enemies}
        viable = {target: result for target, result in viable.items() if result}
        # A fork is useful only when the attacker cannot be taken for an
        # equal or better exchange. Unknown exchanges are treated conservatively.
        take_attacker = [m for m in legal_replies if m.to_square == origin and after.is_capture(m)]
        unsafe = bool(viable) and any((result is None or result["score"] >= 0)
                     for result in (trade_line(after, m) for m in take_attacker))
        major_targets = sorted(s for s in viable if after.piece_type_at(s) in
                               (chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN))
        details = fork_details([after], origin, major_targets, side) if len(major_targets) >= 2 and not unsafe else []
        is_fork = len(details) >= 2
        if is_fork:
            targets = [s for s, _ in details]
            text = word("fork", subject=subject, subject_lower=subject[0].lower()+subject[1:], targets=names([piece_name(after, s) for s in targets])) + " "
            add(text + " ".join(t for _, t in details), [origin] + targets,
                [cue(origin, s, "attack") for s in targets], [(origin, "fork")])
        for target, trade in viable.items():
            if unsafe or is_fork and target in major_targets:
                continue
            if len(trade["moves"]) > 1:
                guided = hypothetical_narrated_trade(after, origin, target, side)
                if not guided or guided["score"] < 0 or len(guided["moves"]) < 2:
                    continue
                trade = guided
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
                        + exchange_sentences([(turn, notation) for turn, notation, *_ in captures],
                                             trade["score"], side))
                add(text, [sq for _, _, a, z, _ in captures for sq in (a, z)],
                    [cue(a, z, k, j+1) for j, (_, _, a, z, k) in enumerate(captures)])
            elif not is_fork:
                discovered = origin != dst and old_piece == own and target not in old
                text = word("attack", subject=subject, target=piece_name(after, target))
                if discovered:
                    text = word("discovered_attack", subject=subject, subject_lower=subject[0].lower()+subject[1:], target=piece_name(after, target))
                add(text, [origin, target], [cue(origin, target, "attack")],
                    [(origin, "discovered")] if discovered else None)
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
                answer = preferred_move(b)
                assessment = narrated_trade(b, answer, [answer.uci()]) if answer in takes else None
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
                    captures_text = alternatives([entry[3][0][1] for entry in options])
                    if even:
                        text = f"If {mover} plays {alternatives(reply_names)}, {responder} can take with {captures_text}"
                    else:
                        connector = narrate("prevention_connector", sum(map(ord, san)) + origin)
                        text = word("prevent", subject=subject, moves=alternatives(reply_names), connector=connector,
                                    captures=captures_text, subject_lower=subject[0].lower()+subject[1:])
                    if len(sources) > 1:
                        followups = [(options[0][3][k][0], alternatives([entry[3][k][1] for entry in options]))
                                     for k in range(1, len(sources))]
                        text += ". " + capture_followups(followups, exchange_result(options[0][2]["score"], side)).rstrip(".")
                    elif even:
                        text += ", leaving an even exchange"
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
        if origin == dst and not escaped:
            lost = sorted(s for s in old - now if s in reachable and s != src and not after.piece_at(s))
            if lost:
                relevant = {chess.Move.from_uci(uci).to_square for uci in top_replies()}
                lost = [square for square in lost if square in relevant]
            if lost:
                add(word("lost_control", squares=names([chess.square_name(s) for s in lost[:4]])),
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
        # A moved defender leaves a line from its *old* square to the
        # exposed piece. The capturing piece's separate arrow is an attack.
        lost_defender = (src in before.attackers(side, target)
                         and dst not in after.attackers(side, target))
        arrows = ([cue(src, target, "hanging")] if lost_defender else [])
        arrows.append(cue(capture.from_square, target, "attack"))
        add(word("hanging", piece=chess.piece_name(friendly.piece_type), square=chess.square_name(target),
                 opponent=opponent, san=after.san(capture)),
            ([src] if lost_defender else []) + [capture.from_square, target], arrows, tone="negative")
    blocked = blocked_slider_lines(before, after, move)
    if blocked:
        sliders = [f"the {color_name(color)} {chess.piece_name(kind)} on {chess.square_name(origin)}"
                   for origin, _, kind, color in blocked]
        enemy_lines = all(color != side for _, _, _, color in blocked)
        own_lines = all(color == side for _, _, _, color in blocked)
        if len(blocked) == 1:
            origin, target, _, _ = blocked[0]
            diagonal = (chess.square_file(origin) != chess.square_file(target)
                        and chess.square_rank(origin) != chess.square_rank(target))
            line = "diagonal" if diagonal else "file" if chess.square_file(origin) == chess.square_file(target) else "rank"
            text = word("block_enemy_line" if enemy_lines else "block_line", line=line, sliders=sliders[0])
        else:
            text = word("block_enemy_lines" if enemy_lines else "block_lines", sliders=names(sliders))
        add(text, [], [cue(origin, target, "control") for origin, target, _, _ in blocked],
            tone="positive" if enemy_lines else "negative" if own_lines else "neutral")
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
        described = dict(front_piece=piece_name(after, ff), back_piece=piece_name(after, bb),
                         attacker_piece=piece_name(after, aa), front=f, back=back, attacker=a)
        if motif["kind"] == "absolute_pin":
            if not viable_capture(after, aa, ff, side):
                continue
            text = word("pin", **described)
        elif motif["kind"] == "skewer_candidate":
            if not exposed_target(after, aa, ff, bb, side):
                continue
            text = word("skewer", **described)
        else:
            if not exposed_target(after, aa, ff, bb, side):
                continue
            text = word("relative_pin", **described)
        marker = "skewer" if motif["kind"] == "skewer_candidate" else "pin"
        add(text, [aa, ff, bb], [cue(aa, ff, "attack")], [(ff, marker)])
    if dst in threatened and piece.piece_type != chess.KING:
        best_reply = preferred_move(after, engine_line)
        replies = [m for m in legal_replies if m == best_reply and m.to_square == dst and after.is_capture(m)]
        checked = [(reply, narrated_trade(after, reply, engine_line)) for reply in replies]
        initial_gain = capture_value(before, move) if before.is_capture(move) else 0
        winning = [(reply, result) for reply, result in checked
                   if result and result["score"] >= initial_gain]
        if winning:
            reply, result = max(winning, key=lambda item: (
                item[1]["score"], -VALUE.get(after.piece_type_at(item[0].from_square), 0)))
            b = after.copy(stack=False)
            sequence = []
            for uci in result["moves"]:
                m = chess.Move.from_uci(uci)
                if m not in b.legal_moves:
                    break
                sequence.append((color_name(b.turn).capitalize(), b.san(m), m.from_square, m.to_square))
                b.push(m)
            final = state_key(b)
            if sequence and final not in trade_seen:
                trade_seen.add(final)
                net = result["score"] - initial_gain
                opponent = color_name(not side).capitalize()
                text = (f"{opponent} can capture the {chess.piece_name(piece.piece_type)} "
                        f"on {chess.square_name(dst)} with {sequence[0][1]}")
                defenders = [sequence[1][2]] if len(sequence) > 1 and sequence[1][3] == dst else []
                if len(sequence) > 1:
                    text += ". " + capture_followups([(mover, notation) for mover, notation, *_ in sequence[1:]],
                                                     exchange_result(net, not side))
                else:
                    text += f", leaving {exchange_result(net, not side)}."
                starts_exchange = before.is_capture(move)
                arrows = [cue(src, dst, "sacrifice" if sacrifice else "move", 1 if starts_exchange else None)]
                squares = [src, dst]
                if defenders and dst not in defense_reported:
                    labels = names([piece_name(after, sq) for sq in defenders])
                    text = (f"{piece_name(after, dst).capitalize()} is under attack and is protected by {labels}. "
                            + text)
                    arrows.extend(cue(sq, dst, "defend") for sq in defenders)
                    squares.extend(defenders)
                    defense_reported.add(dst)
                for i, (_, _, source, target) in enumerate(sequence):
                    mover_side = (not side) if i % 2 == 0 else side
                    kind = ("trade_even" if net == 0 else
                            "trade_gain" if mover_side != side else "trade_reply")
                    squares.extend([source, target])
                    label = i+2 if starts_exchange else i+1 if len(sequence) > 1 else None
                    arrows.append(cue(source, target, kind, label))
                add(text, squares, arrows)
    # Positional themes describe actual changes, independently of the tactical
    # observations above. Do not infer material wins from a theme label.
    themes = positional_themes(before, after, move)
    for theme in themes:
        if theme["theme"] in ("Double check", "Discovered check") and after.is_checkmate():
            continue
        arrows = [cue(a, z, kind) for a, z, kind in theme["arrows"]]
        add(theme["text"], theme["squares"], arrows,
            [theme["marker"]] if theme["marker"] else None)
    # Activity is a fallback for quiet moves only. Other observations already
    # explain captures, attacks, defences, checks and changes to lines.
    if len(parts) == 1 and not after.is_check() and not escaped and not before.is_capture(move) and not before.is_castling(move) and not move.promotion:
        # Compare influence on other squares only. The move's endpoints do
        # not represent a gain or loss of useful activity.
        old_count = len(set(before.attacks(src)) - {src, dst})
        new_count = len(set(after.attacks(dst)) - {src, dst})
        if new_count != old_count:
            kind = chess.piece_name(piece.piece_type)
            intro = f"{name} played {san}" if actual else move_intro(name, san, line_ply)
            if new_count > old_count:
                if unmoved is not None and src in unmoved:
                    text = f"{intro}, developing the {kind}." if actual else f"{intro}, it develops the {kind}."
                else:
                    text = (f"{intro}, moving the {kind} to a more active position." if actual else
                            f"{intro}, it moves the {kind} to a more active position.")
            else:
                text = (f"{intro}, but the {kind} becomes less active." if actual else
                        f"{intro}, but the {kind} becomes less active.")
            parts[0]["text"] = text

    # Mention new central influence only when no more specific insight exists.
    if len(parts) == 1 and not after.is_check() and not before.is_capture(move):
        center = [s for s in (chess.D4, chess.E4, chess.D5, chess.E5)
                  if s != src and s in after.attacks(dst) and not before.is_attacked_by(side, s)
                  and not after.piece_at(s)]
        if center:
            relevant = {chess.Move.from_uci(uci).to_square for uci in top_replies()}
            center = [s for s in center if s in relevant and influence_allowed(after, dst, s)]
        if center:
            add(word("center", squares=names([chess.square_name(s) for s in center])),
                [dst] + center, [cue(dst, s, "control") for s in center], [(dst, "center")])

    # Present the first consequence together with the move and both cues.
    # This keeps the orange move arrow and its first tactical arrow in sync.
    if len(parts) > 1 and not escaped and not move.promotion:
        first = parts[1]
        first_text = first["text"]
        for rendered, canonical in sorted(canonical_phrases.items(), key=lambda item: -len(item[0])):
            if first_text.startswith(rendered):
                first_text = canonical + first_text[len(rendered):]
                break
        verbs = ("attacks ", "protects ", "forks ", "prevents ")
        verb = next((v for v in verbs if first_text.startswith("It " + v)), None)
        if first_text.startswith(("The move opens a line for ", "The move opens lines for ")):
            detail = first_text.replace("The move opens ", "", 1)
            opening = (f"{name} played {san}, opening " + detail if actual else
                       f"{move_intro(name, san, line_ply)}, opening " + detail)
            parts[0] = {"text": opening, "squares": list(dict.fromkeys(parts[0]["squares"] + first["squares"])),
                        "arrows": parts[0]["arrows"] + first["arrows"]}
            parts[0]["tone"] = first.get("tone", "positive")
            if first.get("markers"):
                parts[0]["markers"] = first["markers"]
            parts.pop(1)
        elif first_text.startswith(("The move blocks the ", "The move blocks lines for ")):
            detail = first_text.replace("The move blocks ", "", 1)
            opening = (f"{name} played {san}, blocking " + detail if actual else
                       f"{move_intro(name, san, line_ply)}, blocking " + detail)
            parts[0] = {"text": opening, "squares": list(dict.fromkeys(parts[0]["squares"] + first["squares"])),
                        "arrows": parts[0]["arrows"] + first["arrows"]}
            parts[0]["tone"] = first.get("tone", "neutral")
            parts.pop(1)
        elif verb:
            detail = first_text[3:]
            if actual:
                gerund = {"attacks ": "attacking ", "protects ": "protecting ", "forks ": "forking ", "prevents ": "preventing "}[verb]
                if victim:
                    opening = f"{name} played {san}, capturing the {chess.piece_name(victim)} and " + gerund + detail[len(verb):]
                else:
                    consequence = detail[len(verb):]
                    if verb == "prevents ":
                        split = re.search(r" (because|as|since|given that|considering that) ", consequence)
                        if split:
                            opening = narrate("merge_prevents", phrase_seed % 5, side=name, san=san,
                                              moves=consequence[:split.start()], connector=split.group(1),
                                              reason=consequence[split.end():])
                        else:
                            opening = f"{name} played {san}, preventing {consequence}"
                    else:
                        opening = narrate("merge_" + verb.strip(), phrase_seed % 5, side=name, san=san, detail=consequence)
            else:
                capture = f"it captures the {chess.piece_name(victim)} and " if victim else "it "
                opening = f"{move_intro(name, san, line_ply)}, " + capture + detail
            parts[0] = {"text": opening, "squares": list(dict.fromkeys(parts[0]["squares"] + first["squares"])),
                        "arrows": parts[0]["arrows"] + first["arrows"]}
            parts[0]["tone"] = first.get("tone", "positive")
            if first.get("markers"):
                parts[0]["markers"] = first["markers"]
            parts.pop(1)
    first = parts[0]
    if not first.get("markers"):
        basic = ("promotion" if move.promotion else "checkmate" if after.is_checkmate()
                 else "check" if after.is_check() else "capture" if before.is_capture(move)
                 else "development" if "developing the " in first["text"] else None)
        if basic:
            mark = after.king(not side) if basic in ("check", "checkmate") else dst
            first["markers"] = [{"square": chess.square_name(mark), "kind": basic}]
    for i, part in enumerate(parts):
        canonical = canonical_phrases.get(part["text"].rstrip("."))
        if i and canonical and canonical.startswith("The move blocks "):
            previous = parts[i-1]
            tone = previous.get("tone") or insight_tone(previous["text"], previous["arrows"])
            if tone in ("positive", "negative"):
                prefix = "But " if tone == "positive" else "Also, "
                part["text"] = prefix + canonical[0].lower() + canonical[1:] + "."

    # Vary adjacent hypothetical introductions without adding a repeated "Then".
    last_variant = None
    for i, part in enumerate(parts):
        match = re.match(r"^If (White|Black) (?:plays|responds with|replies with|then plays|answers with) (\S+?)(?=[,. ])", part["text"])
        if match:
            variant = i % 5
            if variant == last_variant:
                variant = (variant + 1) % 5
            part["text"] = narrate("hypothetical", variant, side=match.group(1), san=match.group(2)) + part["text"][match.end():]
            last_variant = variant
        else:
            last_variant = None
    vary_adjacent_recaptures(parts)
    silent = actual and not move.promotion and not after.is_check() and len(parts) == 1 and parts[0]["text"] == f"{name} played {san}."
    if silent:
        parts[0]["text"] = "This move is alright."
    return {"type": "move", "section": section, "frames": frames, "parts": parts, "silent": silent,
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


ISSUE_LABELS = {"inaccuracy", "mistake", "miss", "blunder"}



def short_mate_plan(after, reply, mate):
    """Return one legal mating variation when the reported mate is short.

    The engine's mate score establishes the forced result. Its PV illustrates
    one defence, and is only playable if it actually reaches checkmate.
    """
    if mate is None or not 1 <= abs(mate) <= 6:
        return None
    winner = chess.WHITE if mate > 0 else chess.BLACK
    cursor = after.copy(stack=False)
    frames, attacking = [], []
    for uci in list(reply or [])[:12]:
        try:
            move = chess.Move.from_uci(uci)
        except (ValueError, TypeError):
            return None
        if move not in cursor.legal_moves:
            return None
        side = cursor.turn
        san = cursor.san(move)
        kind = ("checkmate" if san.endswith("#") else "attack"
                if cursor.is_capture(move) or cursor.gives_check(move) else "move")
        cursor.push(move)
        frames.append({"fen": cursor.fen(), "uci": uci, "san": san, "kind": kind})
        if side == winner:
            attacking.append({"uci": uci, "san": san})
        if cursor.is_checkmate():
            if cursor.turn == winner or len(attacking) > 6:
                return None
            return {"side": color_name(winner), "distance": abs(mate),
                    "moves": attacking, "frames": frames}
    return None

def append_mate_plan(step, plan, first=None):
    """Keep a complete mating PV in one insight and one coach step."""
    if not plan:
        return
    sans = [f["san"] for f in plan["frames"]]
    arrows = [cue(chess.Move.from_uci(f["uci"]).from_square, chess.Move.from_uci(f["uci"]).to_square, f["kind"])
              for f in plan["frames"]]
    ep_note = " (the first move is en passant)" if first and "en passant" in first else ""
    step["parts"].append({"text": "One mating line is " + ", ".join(sans) + ep_note + ".",
                          "squares": list(dict.fromkeys(s for a in arrows for s in (a["from"], a["to"]))),
                          "arrows": arrows, "mate_plan": plan, "tone": "negative"})
    step["text"] = " ".join(part["text"] for part in step["parts"])


def issue_context(step, before, move, label, reply=(), alternative=None, mate=None):
    """Attach a concise explanation grounded in the legal engine variation."""
    after = before.copy(stack=False)
    after.push(move)
    plan = short_mate_plan(after, reply, mate)
    if (label or "").lower() not in ISSUE_LABELS:
        append_mate_plan(step, plan)
        return step
    responder = color_name(after.turn).capitalize()
    mover = color_name(before.turn).capitalize()
    cursor = after.copy(stack=False)
    mate_for_responder = mate is not None and mate != 0 and ((mate > 0) == after.turn)
    first = None
    try:
        candidate = chess.Move.from_uci(reply[0]) if reply else None
        if candidate and candidate in cursor.legal_moves:
            san = cursor.san(candidate)
            first = f"{responder} can answer with {san}"
            if cursor.is_en_passant(candidate):
                square = candidate.to_square + (-8 if cursor.turn == chess.WHITE else 8)
                first += f" en passant, capturing the pawn on {chess.square_name(square)}"
            elif cursor.is_capture(candidate):
                first += f", capturing the {chess.piece_name(cursor.piece_type_at(candidate.to_square))}"
    except (ValueError, TypeError):
        pass

    # Some tactical observations already narrate the engine's first capture
    # and recapture. Reuse that prefix rather than announcing it again.
    covered = 0
    mentioned_cursor = after.copy(stack=False)
    existing = " ".join(part["text"] for part in step["parts"])
    search_from = 0
    for uci in list(reply or [])[:4]:
        try:
            candidate = chess.Move.from_uci(uci)
        except (ValueError, TypeError):
            break
        if candidate not in mentioned_cursor.legal_moves:
            break
        who = color_name(mentioned_cursor.turn).capitalize()
        notation = mentioned_cursor.san(candidate)
        pattern = (r"\b" + who + r"\s+(?:can\s+(?:take|capture|recapture|answer|reply|play|make|take back)"
                   r"|replies|responds|answers|plays|follows)\b[^.!?]{0,75}?(?<![\w])"
                   + re.escape(notation) + r"(?![\w+#=])")
        match = re.search(pattern, existing[search_from:])
        if not match:
            break
        search_from += match.end()
        covered += 1
        mentioned_cursor.push(candidate)
    first_in_step = covered > 0
    if first_in_step:
        first = None
    if step.get("silent"):
        step["parts"][0]["text"] = f"{mover} played {before.san(move)}."
    step["silent"] = False
    first_part = step["parts"][0]
    plain = f"{mover} played {before.san(move)}."
    label_text = label.lower()
    article = "an" if label_text == "inaccuracy" else "a"
    if first_part["text"] == plain:
        if mate_for_responder and plan:
            first_part["text"] = (f"{mover} played {before.san(move)}, {article} {label_text}, "
                                  f"as {responder} can force checkmate in {abs(mate)} moves.")
        elif first:
            first_part["text"] = (f"{mover} played {before.san(move)}, {article} {label_text}, "
                                  f"as {first}.")
        else:
            first_part["text"] = f"{mover} played {before.san(move)}, {article} {label_text}."
    else:
        # Keep existing tactical details attached to the move.
        first_part["text"] = first_part["text"].replace(
            f"{mover} played {before.san(move)}",
            f"{mover} played {before.san(move)}, {article} {label_text}", 1)

    details = []
    if first and first.lower() not in first_part["text"].lower():
        details.append(first + ".")
    if mate_for_responder and f"force checkmate in {abs(mate)} moves" not in first_part["text"]:
        details.append(f"{responder} can force checkmate in {abs(mate)} moves.")
    if details or first and first in first_part["text"]:
        arrows = []
        if reply:
            try:
                candidate = chess.Move.from_uci(reply[0])
                if candidate in after.legal_moves:
                    next_board = after.copy(stack=False)
                    next_board.push(candidate)
                    kind = ("checkmate" if next_board.is_checkmate() else "attack"
                            if after.is_capture(candidate) or after.gives_check(candidate) else "move")
                    arrows = [cue(candidate.from_square, candidate.to_square, kind)]
            except (ValueError, TypeError):
                pass
        squares = list(dict.fromkeys(s for a in arrows for s in (a["from"], a["to"])))
        if details:
            step["parts"].append({"text": " ".join(details), "squares": squares, "arrows": arrows, "tone": "negative"})
        elif arrows:
            first_part["arrows"].extend(arrows)
            first_part["squares"] = list(dict.fromkeys(first_part["squares"] + squares))
    if plan:
        append_mate_plan(step, plan, first)
    if not mate_for_responder and not plan and (first or first_in_step):
        cursor = after.copy(stack=False)
        continuation = []
        for uci in list(reply or [])[:4]:
            try:
                candidate = chess.Move.from_uci(uci)
            except (ValueError, TypeError):
                break
            if candidate not in cursor.legal_moves:
                break
            side = cursor.turn
            san = cursor.san(candidate)
            tactical = cursor.is_capture(candidate) or cursor.gives_check(candidate) or bool(candidate.promotion)
            cursor.push(candidate)
            continuation.append((side, san, candidate, tactical, cursor.is_checkmate()))
        if len(continuation) > 1 and any(x[3] for x in continuation[1:]):
            for n, (side, san, candidate, _, mate_move) in enumerate(continuation[max(1, covered):], start=max(1, covered)):
                who = color_name(side).capitalize()
                kind = "checkmate" if mate_move else "attack" if san.endswith("+") or "x" in san else "move"
                arrow = cue(candidate.from_square, candidate.to_square, kind)
                step["parts"].append({"text": narrate("continuation", n - 1, side=who, san=san),
                                      "squares": [arrow["from"], arrow["to"]],
                                      "arrows": [arrow], "tone": "negative"})
    if alternative and not mate_for_responder:
        try:
            best = chess.Move.from_uci(alternative)
            if best in before.legal_moves and best != move:
                step["parts"].append({"text": f"{mover} could instead play {before.san(best)}.",
                                      "squares": [], "arrows": [cue(best.from_square, best.to_square, "move")]})
        except (ValueError, TypeError):
            pass
    step["text"] = " ".join(part["text"] for part in step["parts"])
    return step


def line_mate_plan(root, path, mate, score_from_root=False):
    if not path or mate is None or mate == 0:
        return None
    board = root.copy(stack=False)
    try:
        first = chess.Move.from_uci(path[0])
        if first not in board.legal_moves:
            return None
        winner = chess.WHITE if mate > 0 else chess.BLACK
        board.push(first)
        distance = abs(mate) - (1 if score_from_root and winner == root.turn else 0)
        if distance < 1:
            return None
        signed = distance if winner == chess.WHITE else -distance
        return short_mate_plan(board, path[1:], signed)
    except (ValueError, TypeError):
        return None


def build_lesson(move, human_lines=()):
    if move.label.lower() not in {"good","inaccuracy","mistake","miss","blunder","great","brilliant","tricky"}:
        return []
    root = chess.Board(move.fen_before)
    played = chess.Move.from_uci(move.uci)
    if played not in root.legal_moves:
        return []
    paths = []
    evaluations = {}
    mate_plans = {}
    for i, reply in enumerate(reply_choices(move.after_lines or [], 1)):
        mate_score = reply.get("mate")
        # A forced mating reply is explained in the initial insight. Long
        # variations stay off the board, and short ones have their own replay.
        forced_for_reply = mate_score is not None and mate_score != 0 and ((mate_score > 0) == (not root.turn))
        path = [move.uci] if forced_for_reply else [move.uci] + (reply.get("uci") or [])[:7]
        paths.append(("played", f"played reply line {i+1}", path))
        evaluations[tuple(paths[-1][2])] = reply
        mate_plans[paths[-1][1]] = line_mate_plan(root, paths[-1][2], mate_score)
    if not paths:
        paths.append(("played", "played move", [move.uci]))
    standout = move.label.lower() in {"great","brilliant","tricky"}
    if not standout:
        for i, line in enumerate([l for l in (move.lines or [])
                                  if l.get("uci") and l["uci"][0] != move.uci][:1]):
            paths.append(("alternative", f"alternative line {i+1}", line["uci"][:8]))
            evaluations[tuple(paths[-1][2])] = line
            mate_plans[paths[-1][1]] = line_mate_plan(root, paths[-1][2], line.get("mate"), True)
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
    for section, title, full_path in paths:
        # Ordinary lines cover two full moves. Brilliant replays retain up to
        # four full moves, while a complete mate is replayed in a single step.
        plan = mate_plans.get(title) if section != "brilliant" else None
        path = full_path[:1] if plan else full_path[:8 if section == "brilliant" else 4]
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
        unmoved = getattr(move, "unmoved", None)
        frames = []
        for u in path[:common]:
            candidate = chess.Move.from_uci(u)
            unmoved = advance_unmoved(b, candidate, unmoved)
            frames.append(frame(b, candidate))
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
                                 line_ply=len(frames)-1, unmoved=unmoved,
                                 engine_line=((move.after_lines or [{}])[0].get("uci", [])
                                              if section == "played" and len(frames) == 1
                                              else full_path[len(frames):] if section != "human" else ()))
                if section == "played" and len(frames) == 1:
                    step = issue_context(step, b, candidate, move.label,
                                         (move.after_lines or [{}])[0].get("uci", []),
                                         ((move.lines or [{}])[0].get("uci") or [None])[0],
                                         (move.after_lines or [{}])[0].get("mate"))
                if plan and section != "played" and len(frames) == 1:
                    append_mate_plan(step, plan)
                step["heading"] = "Move analysis" if section == "played" and len(frames) == 1 else heading
                steps.append(step)
                seen.setdefault(key, len(steps))
            steps[-1]["line"] = full_line
            unmoved = advance_unmoved(b, candidate, unmoved)
            b = next_board
        line_steps = [step for step in steps[line_start:] if step["type"] in ("move", "reference")]
        line_heading = "Move analysis" if section == "played" else heading
        for number, step in enumerate(line_steps, 1):
            step.update(heading=line_heading, line_step=number, line_total=len(line_steps))
        previous = path[:len(frames)]
    steps.append({"type": "end", "heading": "Review complete", "frames": list(frames) if paths else [], "parts": [], "text":
                  "You are good to go. If you have more questions, ask in coach chat."})
    return steps


def exploration_lesson(before, uci, label, unmoved=None, reply=(), alternative=None, mate=None):
    # Explorations and self-analysis explain every legal move in a single step.
    board = chess.Board(before)
    move = chess.Move.from_uci(uci)
    if move not in board.legal_moves:
        return []
    after = board.copy(stack=False)
    f = frame(after, move)
    step = move_step(board, move, [f], "played", board.turn, set(), unmoved=unmoved, engine_line=reply)
    return [issue_context(step, board, move, label, reply, alternative, mate)]


def quick_lesson(before, uci, unmoved=None, label=None, reply=(), alternative=None, mate=None):
    # Explain the current move with the same board evidence as a learner move,
    # without constructing played, alternate, human or Brilliant continuations.
    board = chess.Board(before)
    move = chess.Move.from_uci(uci)
    if move not in board.legal_moves:
        return []
    after = board.copy(stack=False)
    f = frame(after, move)
    step = move_step(board, move, [f], "played", board.turn, set(), unmoved=unmoved, engine_line=reply)
    step = issue_context(step, board, move, label, reply, alternative, mate)
    step["section"] = "opponent"
    step["heading"] = "Move analysis"
    return [step]
