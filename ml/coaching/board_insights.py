"""Deterministic, replayable chess observations for review coaching.

Attack maps describe geometry. Exchange scores describe a bounded, legal
capture-only tree on one square. They do not prove a forced tactical outcome.
"""
import hashlib
import chess
from ml.coaching.board_tactics import ray_motifs

VALUE = {chess.PAWN: 100, chess.KNIGHT: 320, chess.BISHOP: 320,
         chess.ROOK: 500, chess.QUEEN: 900, chess.KING: 20000}
FILES = "abcdefgh"

def color_name(colour):
    return "white" if colour else "black"

# Stable variation keeps saved explanations consistent between visits.
TEMPLATES = {
    "move": ("{side} plays {san}.", "{side} chooses {san}."),
    "attack": ("From {dst}, the {piece} attacks {targets}.",
               "The {piece} on {dst} now attacks {targets}."),
    "defend": ("The {piece} on {dst} now protects {targets}.",
               "From {dst}, the {piece} supports {targets}."),
    "control": ("The {piece} adds control of {squares}.",
                "From {dst}, the {piece} now covers {squares}."),
    "fork": ("The {piece} on {dst} attacks {targets} at once, creating a fork.",
             "From {dst}, the {piece} forks {targets}."),
    "pin": ("The {piece} on {dst} pins {front} to the king on {back}.",
            "{front} is pinned to the king on {back} by the {piece} on {dst}."),
    "discovered": ("Moving the {piece} opens a line from {origin} to {targets}.",
                   "The move uncovers an attack from {origin} against {targets}."),
    "capture": ("{san} captures the {victim}.", "{side} takes the {victim} with {san}."),
    "check": ("{san} gives check, so the king must be made safe.",
              "With {san}, {side} gives check."),
    "mate": ("{san} is checkmate.", "{side} delivers checkmate with {san}."),
    "castle": ("With {san}, {side} castles and moves the rook toward the centre.",
               "{side} castles with {san}, moving both king and rook."),
    "promotion": ("{san} promotes the pawn to a {promoted}.",
                  "The pawn promotes to a {promoted} with {san}."),
    "relative_pin": ("The {piece} on {dst} lines up {front} with {behind}. Moving the front piece may expose the piece behind it.",
                     "{front} stands between the {piece} on {dst} and {behind}; this is a relative pin candidate."),
    "skewer": ("The {piece} on {dst} attacks {front}, with {behind} behind it on the same line.",
               "{front} stands in front of {behind} on the {piece}'s attack line."),
    "reply_capture": ("{opponent} can capture {target} with {reply}; the capture-only exchange favours {opponent} by about {amount} points.",
                      "The move leaves {target} open to {reply}. In a capture-only exchange, {opponent} gains about {amount} points."),
    "exchange": ("If the {piece} captures {target}, the best capture-only exchange gains about {amount} material points for {side}.",
                 "A local exchange on {target} after {piece} captures favours {side} by about {amount} points."),
    "contested": ("On {square}, {side} has {ours} geometric attackers and {opponent} has {theirs}. The count alone does not establish a safe move there.",
                  "{side} covers {square} with {ours} piece(s), against {theirs} from {opponent}. This is a geometric count."),
}


TEMPLATES["attack"] += (
    "The {piece} on {dst} puts pressure on {targets}.",
    "From its new square, the {piece} attacks {targets}.",
    "The move brings the {piece} into an attack on {targets}.",
    "The {piece}'s new line reaches {targets}.",
    "The {piece} now has {targets} in its sights.",
    "The move directs the {piece} against {targets}.",
    "From {dst}, pressure falls on {targets}.",
    "The {piece} on {dst} makes contact with {targets}.",
)
TEMPLATES["defend"] += (
    "From its new square, the {piece} supports {targets}.",
    "The {piece} now guards {targets}.",
    "The move adds the {piece} as a defender of {targets}.",
    "The {piece} on {dst} gives support to {targets}.",
    "The new placement protects {targets} with the {piece}.",
    "From {dst}, the {piece} covers {targets}.",
    "The {piece} connects with {targets} as a defender.",
    "The {piece}'s new line supports {targets}.",
)
TEMPLATES["fork"] += (
    "The {piece} on {dst} attacks multiple targets in a fork: {targets}.",
    "The {piece} forks {targets} from {dst}.",
    "The move creates a fork against {targets} with the {piece}.",
    "From {dst}, the {piece} attacks {targets} simultaneously.",
    "The {piece} uses a double attack against {targets}.",
    "The new square gives the {piece} a fork on {targets}.",
    "Two or more targets are attacked by the {piece} on {dst}: {targets}.",
    "The {piece}'s attack reaches {targets} at the same time.",
)
TEMPLATES["pin"] += (
    "The {piece} on {dst} restricts {front} against the king on {back}.",
    "Moving {front} off the line would expose the king on {back} to the {piece}.",
    "The line from {dst} pins {front} to the king on {back}.",
    "The king on {back} sits behind {front} on the {piece}'s line.",
    "The {piece} attacks {front}, which is pinned to the king on {back}.",
    "An absolute pin links the {piece} on {dst} to the king on {back}, through {front}.",
    "The {piece} on {dst} restricts {front} by pinning it to the king on {back}.",
    "Along the {piece}'s line, {front} shields the king on {back}.",
)
TEMPLATES["control"] += (
    "The {piece} now covers {squares} from {dst}.",
    "The move adds the {piece}'s influence over {squares}.",
    "From {dst}, the {piece} takes control of {squares}.",
    "The {piece} reaches {squares} from its new square.",
    "The new placement adds coverage of {squares}.",
    "The {piece} on {dst} adds another attacker to {squares}.",
    "The {piece}'s new route covers {squares}.",
    "The move gives the {piece} influence over {squares}.",
)
TEMPLATES["exchange"] += (
    "A capture on {target} by the {piece} has a favourable capture-only balance of about {amount} points for {side}.",
    "In a local exchange on {target}, the {piece}'s capture gains about {amount} points for {side}.",
    "If {side} takes on {target} with the {piece}, the capture-only estimate is +{amount} points.",
    "The capture sequence on {target} is estimated to favour {side} by {amount} points.",
    "The {piece} can take on {target}; the local exchange estimate is +{amount} for {side}.",
    "A capture-only calculation on {target} gives {side} about {amount} points of material.",
    "Taking on {target} with the {piece} looks favourable in the local exchange calculation, by about {amount} points for {side}.",
    "The local recapture sequence after the {piece} takes on {target} is estimated at +{amount} points for {side}.",
)


def phrase(kind, key, **values):
    variants = TEMPLATES[kind]
    index = int(hashlib.sha256((kind + key).encode()).hexdigest()[:8], 16) % len(variants)
    return variants[index].format(**values)


def names(items):
    return " and ".join(items) if len(items) <= 2 else ", ".join(items[:-1]) + " and " + items[-1]


def piece_name(board, sq):
    p = board.piece_at(sq)
    return f"the {color_name(p.color)} {chess.piece_name(p.piece_type)} on {chess.square_name(sq)}" if p else ""


def influence_allowed(board, origin, target):
    piece = board.piece_at(origin)
    return bool(piece and (not board.is_pinned(piece.color, origin) or
                           bool(board.pin_mask(piece.color, origin) & chess.BB_SQUARES[target])))


def arrow(src, dst, kind):
    return {"from": chess.square_name(src), "to": chess.square_name(dst), "kind": kind}


def defense_survives(board, defender, target, side, assess):
    """Require this defender to recapture without losing material after every
    legal capture of the target. Geometry alone is insufficient.
    """
    victim = board.piece_at(target)
    if not victim or victim.color != side or victim.piece_type == chess.KING or board.turn == side:
        return False
    attacks = [m for m in board.legal_moves if m.to_square == target and board.is_capture(m)]
    # A geometrical attack that loses material needs no defensive claim.
    attacks = [m for m in attacks if (score := assess(board, m)) is not None and score >= 0]
    if not attacks:
        return False
    for attack in attacks:
        after = board.copy(stack=False)
        value = VALUE[victim.piece_type]
        if attack.promotion:
            value += VALUE[attack.promotion] - VALUE[chess.PAWN]
        after.push(attack)
        replies = [m for m in after.legal_moves if m.from_square == defender
                   and m.to_square == target and after.is_capture(m)]
        if not replies:
            return False
        scores = [assess(after, reply) for reply in replies]
        if not any(score is not None and score >= value for score in scores):
            return False
    return True


def exchange_score(board, source, target, limit=160):
    """Best legal capture from source, then optional recaptures on target.

    Returns None when the hypothetical turn is invalid or the tree is too
    large. A quiet move, zwischenzug or an attack elsewhere is outside SEE.
    """
    piece = board.piece_at(source)
    victim = board.piece_at(target)
    if not piece or not victim or piece.color == victim.color or victim.piece_type == chess.KING:
        return None
    start = board.copy(stack=False)
    start.turn = piece.color
    start.ep_square = None
    if not start.is_valid():
        return None
    nodes = [0]

    def captures(b, origin=None):
        return [m for m in b.legal_moves if m.to_square == target and b.is_capture(m)
                and (origin is None or m.from_square == origin)]

    def value(b, move):
        captured = b.piece_type_at(move.to_square)
        gain = VALUE.get(captured, 0)
        if move.promotion:
            gain += VALUE[move.promotion] - VALUE[chess.PAWN]
        return gain

    def reply(b, depth):
        nodes[0] += 1
        if nodes[0] > limit or depth > 10:
            raise OverflowError
        best = 0
        for move in captures(b):
            gain = value(b, move)
            b.push(move)
            try:
                net = gain - reply(b, depth + 1)
            finally:
                b.pop()
            best = max(best, net)
        return best

    choices = captures(start, source)
    if not choices:
        return None
    scores = []
    try:
        for move in choices:
            gain = value(start, move)
            start.push(move)
            try:
                scores.append(gain - reply(start, 1))
            finally:
                start.pop()
    except OverflowError:
        return None
    return max(scores)


def move_insights(board, move, path):
    """One cue per insight, all tied to the exact post-move position."""
    if move not in board.legal_moves:
        return []
    before = board.copy(stack=False)
    side = board.turn
    p = board.piece_at(move.from_square)
    san = board.san(move)
    after = board.copy(stack=False)
    after.push(move)
    dst = move.to_square
    square = chess.square_name
    values = dict(side=color_name(side).capitalize(), san=san,
                  piece=chess.piece_name(p.piece_type), src=square(move.from_square), dst=square(dst))
    result = []

    def add(kind, marked=(), arrows=(), **extra):
        result.append({"kind": kind, "text": phrase(kind, after.fen() + kind + str(extra), **{**values, **extra}),
                       "squares": list(dict.fromkeys(marked)), "arrows": list(arrows),
                       "path": list(path), "fen": after.fen()})

    move_arrow = [arrow(move.from_square, dst, "move")]
    add("move", [square(move.from_square), square(dst)], move_arrow)
    if after.is_checkmate():
        add("mate", [square(dst)])
        return result
    if after.is_check():
        add("check", [square(dst), square(after.king(not side))], move_arrow)
    if before.is_capture(move):
        victim = chess.PAWN if before.is_en_passant(move) else before.piece_type_at(dst)
        add("capture", [square(dst)], move_arrow, victim=chess.piece_name(victim))
    if before.is_castling(move):
        add("castle", [square(dst)], move_arrow)
    if move.promotion:
        add("promotion", [square(dst)], move_arrow, promoted=chess.piece_name(move.promotion))

    targets = sorted(s for s in after.attacks(dst) if after.color_at(s) == (not side)
                     and influence_allowed(after, dst, s)
                     and (score := exchange_score(after, dst, s)) is not None and score >= 0)
    if targets:
        labels = names([piece_name(after, s) for s in targets])
        fork_targets = [s for s in targets if after.piece_type_at(s) in
                        (chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN)
                        and (score := exchange_score(after, dst, s)) is not None and score >= 0]
        kind = "fork" if len(fork_targets) >= 2 else "attack"
        shown = fork_targets if kind == "fork" else targets
        add(kind, [square(dst)] + [square(s) for s in shown],
            [arrow(dst, s, "attack") for s in shown],
            targets=names([piece_name(after, s) for s in shown]))
        for target in targets:
            gain = exchange_score(after, dst, target)
            if gain is not None and gain > 0 and after.piece_type_at(target) != chess.KING:
                add("exchange", [square(dst), square(target)], [arrow(dst, target, "attack")],
                    target=square(target), amount=f"{gain / 100:g}")

    friends = sorted(s for s in after.attacks(dst) if after.color_at(s) == side
                     and influence_allowed(after, dst, s))
    # Only highlight newly supported pieces, comparing the moving piece's
    # previous influence. Castling and promotion are handled by the board.
    old = set(before.attacks(move.from_square))
    friends = [s for s in friends if s not in old and after.piece_type_at(s) != chess.KING
               and defense_survives(after, dst, s, side,
                                    lambda b, m: exchange_score(b, m.from_square, m.to_square))]
    if friends:
        add("defend", [square(dst)] + [square(s) for s in friends],
            [arrow(dst, s, "defend") for s in friends],
            targets=names([piece_name(after, s) for s in friends]))

    # Newly revealed attacks by stationary sliders.
    for origin, slider in sorted(after.piece_map().items()):
        if origin == dst or slider.color != side or before.piece_at(origin) != slider:
            continue
        if slider.piece_type not in (chess.BISHOP, chess.ROOK, chess.QUEEN):
            continue
        revealed = [s for s in sorted(after.attacks(origin)) if after.color_at(s) == (not side)
                    and s not in before.attacks(origin)]
        if revealed:
            add("discovered", [square(origin)] + [square(s) for s in revealed],
                [arrow(origin, s, "attack") for s in revealed],
                origin=piece_name(after, origin), targets=names([piece_name(after, s) for s in revealed]))
            for target in revealed:
                gain = exchange_score(after, origin, target)
                if gain is not None and gain > 0:
                    add("exchange", [square(origin), square(target)], [arrow(origin, target, "attack")],
                        piece=chess.piece_name(slider.piece_type), target=square(target), amount=f"{gain / 100:g}")

    # Check actual legal opponent captures that are newly available or target
    # the moved piece. These are local exchange estimates, not forced wins.
    for reply in after.legal_moves:
        if not after.is_capture(reply) or after.is_en_passant(reply):
            continue
        target = reply.to_square
        victim = after.piece_at(target)
        if not victim or victim.color != side:
            continue
        if target != dst and before.piece_at(target) == victim and before.is_attacked_by(not side, target):
            continue
        gain = exchange_score(after, reply.from_square, target)
        if gain is not None and gain > 0:
            add("reply_capture", [square(reply.from_square), square(target)],
                [arrow(reply.from_square, target, "attack")], opponent=color_name(not side).capitalize(),
                target=piece_name(after, target), reply=after.san(reply), amount=f"{gain / 100:g}")
            break

    for motif in ray_motifs(after):
        if motif["kind"] != "absolute_pin" or motif["attacker"]["colour"] != color_name(side):
            continue
        front, back, attacker = motif["front"], motif["behind"], motif["attacker"]
        fs, bs, ats = (chess.parse_square(x["square"]) for x in (front, back, attacker))
        if before.is_pinned(not side, fs):
            continue
        add("pin", [square(ats), square(fs), square(bs)], [arrow(ats, fs, "attack")],
            dst=square(ats), piece=attacker["piece"], front=piece_name(after, fs), back=square(bs))
        break

    for motif in ray_motifs(after):
        if motif["kind"] != "relative_pin_candidate" or motif["attacker"]["colour"] != color_name(side):
            continue
        a, f, b = (chess.parse_square(motif[k]["square"]) for k in ("attacker", "front", "behind"))
        if a != dst and a in before.piece_map() and f in before.attacks(a):
            continue
        add("relative_pin", [square(a), square(f), square(b)], [arrow(a, f, "attack")],
            dst=square(a), piece=chess.piece_name(after.piece_type_at(a)),
            front=piece_name(after, f), behind=piece_name(after, b))

    for motif in ray_motifs(after):
        if motif["kind"] != "skewer_candidate" or motif["attacker"]["colour"] != color_name(side):
            continue
        a, f, b = (chess.parse_square(motif[k]["square"]) for k in ("attacker", "front", "behind"))
        if a != dst and a in before.piece_map() and f in before.attacks(a):
            continue
        add("skewer", [square(a), square(f), square(b)], [arrow(a, f, "attack")],
            dst=square(a), piece=chess.piece_name(after.piece_type_at(a)),
            front=piece_name(after, f), behind=piece_name(after, b))
        break

    centre = {chess.D4, chess.E4, chess.D5, chess.E5}
    controlled = [s for s in after.attacks(dst) if s not in old and not after.piece_at(s)
                  and influence_allowed(after, dst, s)]
    controlled.sort(key=lambda s: (s not in centre, -len(after.attackers(not side, s)), s))
    controlled = controlled[:6]
    if controlled:
        add("control", [square(dst)] + [square(s) for s in controlled],
            [arrow(dst, s, "control") for s in controlled], squares=names([square(s) for s in controlled]))
        for s in controlled:
            ours, theirs = len(after.attackers(side, s)), len(after.attackers(not side, s))
            if theirs:
                add("contested", [square(s)], [arrow(dst, s, "control")],
                    square=square(s), ours=ours, theirs=theirs, opponent=color_name(not side).capitalize())
                break
    return result


def competitive(lines, side, limit=3):
    """Keep distinct legal first choices near the best score for the mover."""
    if not lines:
        return []
    top = lines[0]
    result, seen = [], set()
    for line in lines:
        moves = line.get("uci") or []
        if not moves or moves[0] in seen:
            continue
        if top.get("mate") is not None or line.get("mate") is not None:
            close = top.get("mate") == line.get("mate")
        else:
            a, b = top.get("cp"), line.get("cp")
            close = a is not None and b is not None and abs(a - b) <= 35
        if result and not close:
            continue
        result.append(line)
        seen.add(moves[0])
        if len(result) == limit:
            break
    return result


def review_insights(move):
    root = chess.Board(move.fen_before)
    played = chess.Move.from_uci(move.uci)
    if played not in root.legal_moves:
        return {"played": [], "alternatives": []}

    memo = {}

    def sequence(raw):
        board, path, steps = root.copy(stack=False), [], []
        for uci in raw[:8]:
            try:
                candidate = chess.Move.from_uci(uci)
            except ValueError:
                break
            if candidate not in board.legal_moves:
                break
            path.append(uci)
            key = (board.fen(), uci)
            if key not in memo:
                memo[key] = move_insights(board, candidate, [])
            steps.extend({**item, "path": list(path)} for item in memo[key])
            board.push(candidate)
        return steps

    replies = competitive(move.after_lines or [], not root.turn)
    played_options = []
    for reply in replies or [{}]:
        path = [move.uci] + (reply.get("uci") or [])[:7]
        played_options.append({"title": "Played move" if not reply else "Reply " + str(len(played_options) + 1),
                               "moves": path, "insights": sequence(path)})
    alternatives = []
    for line in competitive(move.lines or [], root.turn):
        path = (line.get("uci") or [])[:8]
        if path and path[0] != move.uci:
            alternatives.append({"title": "Alternative " + str(len(alternatives) + 1),
                                 "moves": path, "insights": sequence(path)})
    return {"played": played_options, "alternatives": alternatives}


def use_language_model(mode, move):
    if mode == "llm":
        return True
    if mode != "hybrid":
        return False
    # Hybrid only requests prose for complex, consequential positions with
    # little concrete tactical evidence. This is deliberately conservative.
    if move.label.lower() not in ("mistake", "blunder", "great", "brilliant", "tricky"):
        return False
    board = chess.Board(move.fen_before)
    candidate = chess.Move.from_uci(move.uci)
    steps = move_insights(board, candidate, [move.uci])
    concrete = any(s["kind"] in ("fork", "pin", "discovered", "exchange", "mate", "check") for s in steps)
    return not concrete and bool(move.lines and move.after_lines)
