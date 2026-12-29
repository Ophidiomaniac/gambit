"""Build read-only, piece-by-piece teaching steps from the authored positions."""
import chess
from ml.patterns.engine import board_for
from ml.patterns.routes import ORIGINS
from ml.openings.videos import BISHOP_PIN_VIDEOS
from ml.patterns.catalog import PINNED_IDS

PIECE = {chess.PAWN: "pawn", chess.KNIGHT: "knight", chess.BISHOP: "bishop",
         chess.ROOK: "rook", chess.QUEEN: "queen", chess.KING: "king"}
CENTRE = {chess.D4, chess.E4, chess.D5, chess.E5, chess.C3, chess.F3, chess.C6, chess.F6}
ORDER = {chess.KING: 0, chess.QUEEN: 1, chess.ROOK: 2, chess.BISHOP: 3, chess.KNIGHT: 4, chess.PAWN: 5}
def colour(side):
    return "White" if side else "Black"


def name(piece):
    return colour(piece.color) + " " + PIECE[piece.piece_type]


def square(sq):
    return chess.square_name(sq)


def joined(items):
    return ", ".join(items[:-1]) + " and " + items[-1] if len(items) > 1 else (items[0] if items else "")


def positional_role(board, sq, piece):
    side, kind = piece.color, piece.piece_type
    file = chess.square_file(sq)
    rank = chess.square_rank(sq)
    own_pawns = board.pieces(chess.PAWN, side)
    enemy_pawns = board.pieces(chess.PAWN, not side)
    if kind == chess.PAWN:
        ahead = lambda r: r > rank if side else r < rank
        blockers = [p for p in enemy_pawns if abs(chess.square_file(p)-file) <= 1
                    and ahead(chess.square_rank(p))]
        if not blockers:
            return "It is a passed pawn. Its promotion route can tie down the enemy king or pieces."
        neighbours = [p for p in own_pawns if abs(chess.square_file(p)-file) == 1]
        return ("Friendly pawns on adjacent files can support the structure." if neighbours else
                "It has no friendly pawn on an adjacent file, so it may need piece support.")
    if kind == chess.ROOK:
        friendly = any(chess.square_file(p) == file for p in own_pawns)
        enemy = any(chess.square_file(p) == file for p in enemy_pawns)
        if not friendly and not enemy:
            return "The file is open, so look for an entry square on it."
        if not friendly:
            return "The file is half-open for this rook. An enemy pawn may be a target."
        return "A friendly pawn is on its file. Look for a rank or a pawn break that frees the rook."
    if kind == chess.BISHOP:
        light = bool(chess.BB_LIGHT_SQUARES & chess.BB_SQUARES[sq])
        same = [p for p in own_pawns if bool(chess.BB_LIGHT_SQUARES & chess.BB_SQUARES[p]) == light]
        return ("It shares its square colour with friendly pawns on " + joined([square(p) for p in same[:4]]) +
                ". Check whether they restrict its diagonals." if same else
                "No friendly pawn occupies its square colour. Look for useful diagonals across the board.")
    if kind == chess.KNIGHT:
        challengers = [p for p in enemy_pawns if abs(chess.square_file(p)-file) == 1 and
                       (chess.square_rank(p) > rank if side else chess.square_rank(p) < rank)]
        if not challengers:
            return "No enemy pawn on an adjacent file can readily challenge it from ahead. Test this square as an outpost."
        return "An enemy pawn may challenge its square. Check whether that advance is practical."
    if kind == chess.KING:
        material = sum(len(board.pieces(k, c)) for k in (chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT)
                       for c in (chess.WHITE, chess.BLACK))
        return ("With few attacking pieces left, the king can help support a passed pawn or attack targets."
                if material <= 2 else "Check open files and enemy attacking pieces near the king before loosening its shelter.")
    if kind == chess.QUEEN:
        return "The queen can coordinate threats across the board. Check whether a minor piece can gain time by attacking it."
    return ""


def piece_note(board, sq):
    piece = board.piece_at(sq)
    side, kind = piece.color, piece.piece_type
    targets = set(board.attacks(sq))
    friends = sorted((t for t in targets if board.piece_at(t) and board.color_at(t) == side), key=square)
    enemies = sorted((t for t in targets if board.piece_at(t) and board.color_at(t) != side), key=square)
    central = sorted(targets & CENTRE, key=square)
    defenders = list(board.attackers(side, sq))
    attackers = list(board.attackers(not side, sq))
    text = [f"The {name(piece).lower()} on {square(sq)}"]
    if kind == chess.PAWN:
        forward = sq + (8 if side else -8)
        if 0 <= forward < 64 and board.piece_at(forward):
            text[0] += f" is blocked on {square(forward)}"
        elif 0 <= forward < 64:
            text[0] += f" can advance toward {square(forward)}"
        else:
            text[0] += " has reached the final rank"
        text.append("It controls " + joined([square(t) for t in sorted(targets)]) + ".") if targets else None
    elif kind == chess.KING:
        shelter = [square(t) for t in board.attacks(sq) if board.piece_at(t) == chess.Piece(chess.PAWN, side)]
        text[0] += " anchors the king-safety assessment"
        text.append(("Adjacent friendly pawns are on " + joined(shelter) + ".") if shelter else
                    "Check its escape squares and distance from the centre.")
    else:
        text[0] += " influences " + str(len(targets)) + " squares geometrically"
        if central:
            text.append("Its central influence includes " + joined([square(t) for t in central]) + ".")
    text[0] += "."
    if friends:
        text.append("It geometrically protects " + joined([PIECE[board.piece_at(t).piece_type] + " on " + square(t) for t in friends[:3]]) + ".")
    if enemies:
        text.append("It attacks " + joined([PIECE[board.piece_at(t).piece_type] + " on " + square(t) for t in enemies[:3]]) + ".")
    if attackers:
        text.append("It is attacked from " + joined([square(t) for t in attackers[:3]]) +
                    (" and has no geometric defender." if not defenders else " and has support from " + joined([square(t) for t in defenders[:3]]) + "."))
    elif defenders:
        text.append("It is supported from " + joined([square(t) for t in defenders[:3]]) + ".")
    if board.is_pinned(side, sq):
        text.append("It is pinned to the king, so some apparent moves are illegal.")
    role = positional_role(board, sq, piece)
    if role:
        text.append(role)
    return " ".join(text)


def replay(board, moves):
    b = board.copy()
    out = [{"fen": b.fen(), "san": None, "uci": None}]
    for uci in moves:
        m = chess.Move.from_uci(uci)
        if m not in b.legal_moves:
            break
        san = b.san(m)
        b.push(m)
        out.append({"fen": b.fen(), "san": san, "uci": uci})
    return out


def step(title, body, board, highlight=None, line=None):
    return {"title": title, "body": body, "fen": board.fen(), "highlight": highlight,
            "line": line or []}


def material_balance(board, side):
    values = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9}
    return sum(v * (len(board.pieces(k, side)) - len(board.pieces(k, not side))) for k, v in values.items())


def line_consequence(board, moves):
    end = board.copy()
    for uci in moves:
        move = chess.Move.from_uci(uci)
        if move not in end.legal_moves:
            break
        end.push(move)
    change = material_balance(end, board.turn) - material_balance(board, board.turn)
    if change:
        direction = "gains" if change > 0 else "gives up"
        amount = abs(change)
        return (f"Across the displayed sequence, {colour(board.turn)} {direction} material worth "
                f"{amount} pawn" + ("s" if amount != 1 else "") + " relative to the starting balance.")
    return "The displayed sequence leaves the material balance unchanged."


def candidate_step(board, candidate, label, plan, caution=None):
    moves = candidate["moves"]
    if not moves:
        return step(label, "No continuation was available.", board)
    move = chess.Move.from_uci(moves[0])
    piece = board.piece_at(move.from_square)
    san = board.san(move)
    capture = board.piece_at(move.to_square)
    after = board.copy()
    after.push(move)
    body = f"{colour(board.turn)} plays {san}, moving the {PIECE[piece.piece_type]} from {square(move.from_square)} to {square(move.to_square)}."
    if capture:
        body += " It captures the " + PIECE[capture.piece_type] + "."
    if after.is_check():
        body += " The move gives check."
    if board.is_castling(move):
        body += " Castling brings the rook toward the centre and relocates the king."
    controlled = sorted(set(after.attacks(move.to_square)) & CENTRE, key=square)
    if controlled:
        body += " From its new square it influences " + joined([square(t) for t in controlled]) + "."
    targets = [t for t in after.attacks(move.to_square)
               if after.piece_at(t) and after.color_at(t) != piece.color]
    if targets:
        body += " It also attacks " + joined([PIECE[after.piece_at(t).piece_type] + " on " + square(t) for t in targets[:3]]) + "."
    if len(moves) > 1:
        reply = chess.Move.from_uci(moves[1])
        body += f" In the engine line, {colour(after.turn)} replies {after.san(reply)}."
        taken = after.piece_at(reply.to_square)
        if after.is_capture(reply) and taken:
            body += " That reply captures the " + PIECE[taken.piece_type] + "."
    body += " " + line_consequence(board, moves)
    if caution:
        body += " " + caution
    else:
        if label.startswith("Engine first"):
            body += " Stockfish ranks this first at depth 13."
        else:
            body += " Stockfish considers this an alternative at depth 13."
        body += " Compare the resulting placement with the plan. " + plan
    return step(label, body, board, square(move.from_square), replay(board, moves))


def route(pattern, base):
    if "/" in pattern.setup:
        return step(pattern.context, ORIGINS.get(pattern.id, "This teaching diagram isolates the structure. Compare the routes and plans for both sides."), base)
    board = chess.Board()
    moves = []
    for san in pattern.setup.split():
        move = board.parse_san(san)
        moves.append(move.uci())
        board.push(move)
    return step(pattern.context, "This move order reaches the study position. Replay it and compare the resulting piece placement with the plans for each side.",
                chess.Board(), line=replay(chess.Board(), moves))


def position_checklist(board, side):
    centre = [square(s) for s in sorted(CENTRE) if board.piece_at(s) == chess.Piece(chess.PAWN, side)]
    king = board.king(side)
    king_text = square(king) if king is not None else "off the board"
    open_files = []
    for file in range(8):
        if not any(chess.square_file(p) == file for c in (chess.WHITE, chess.BLACK)
                   for p in board.pieces(chess.PAWN, c)):
            open_files.append("abcdefgh"[file])
    text = f"{colour(side)}'s king is on {king_text}. "
    text += ("Central pawns occupy " + joined(centre) + ". " if centre else
             "There are no friendly pawns on the central squares marked in this study. ")
    text += ("Open files: " + joined(open_files) + "." if open_files else "Every file still contains a pawn.")
    return text


def pin_curriculum(pattern):
    from ml.curriculum.content import CONTENT
    return CONTENT["patterns"]["pinned_curricula"][pattern.id]


def sections(pattern, analysis=None):
    if pattern.id in PINNED_IDS:
        return pin_curriculum(pattern)
    base = board_for(pattern)
    groups = []
    for side, key, plan in ((chess.WHITE, "white", pattern.white), (chess.BLACK, "black", pattern.black)):
        board = board_for(pattern, side)
        prefix = colour(side)
        overview = [
            step(pattern.title, "Study " + pattern.context + " with " + prefix +
                 " to move. First identify the important features of the diagram.", board),
            step("Position checklist", position_checklist(board, side), board),
            step(prefix + "'s plan", plan, board)]
        groups.append({"title": prefix + " · Position overview", "steps": overview})
        squares = sorted(board.piece_map(), key=lambda sq: (
            board.color_at(sq) != side, ORDER[board.piece_at(sq).piece_type], square(sq)))
        groups.append({"title": prefix + " · One piece at a time", "steps": [
            step(name, piece_note(board, sq), board, square(sq))
            for sq in squares
            for name in [colour(board.color_at(sq)) + " " + PIECE[board.piece_at(sq).piece_type] + " · " + square(sq)]]})
        groups.append({"title": prefix + " · Typical route", "steps": [
            route(pattern, base),
            step("From the route to the plan", plan + " Compare the placement with the study diagram.", board)]})
        data = (analysis or {}).get(key)
        options = []
        risks = []
        if data:
            for index, candidate in enumerate(data["options"]):
                options.append(candidate_step(board, candidate,
                    "Engine first choice" if index == 0 else "Alternative " + str(index), plan))
            risk = data.get("risk")
            if risk and risk["moves"]:
                loss = data["options"][0]["score"] - risk["score"]
                label = "Risky option" if loss >= 100 else "Less preferred option"
                risks.append(candidate_step(board, risk, label, plan,
                    "Compare the reply and the resulting position with the first choice."))
        groups.append({"title": prefix + " · Candidate moves", "steps": options})
        groups.append({"title": prefix + " · Traps and cautions", "steps": risks + [
            step("What to avoid", pattern.caution, board)]})
    return groups
