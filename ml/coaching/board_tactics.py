"""Fast board-derived observations for coaching. Geometric clues are not proofs."""
import chess

VALUES = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5,
          chess.QUEEN: 9, chess.KING: 100}
DIRECTIONS = {
    chess.BISHOP: ((1, 1), (1, -1), (-1, 1), (-1, -1)),
    chess.ROOK: ((1, 0), (-1, 0), (0, 1), (0, -1)),
}
DIRECTIONS[chess.QUEEN] = DIRECTIONS[chess.BISHOP] + DIRECTIONS[chess.ROOK]


def colour_name(colour):
    return "white" if colour else "black"


def piece_at(board, square):
    piece = board.piece_at(square)
    return ({"colour": colour_name(piece.color), "piece": chess.piece_name(piece.piece_type),
             "square": chess.square_name(square)} if piece else None)


def influence(board, square):
    piece = board.piece_at(square)
    if not piece:
        return {"controlled_squares": [], "attacks": [], "protects": []}
    squares = sorted(board.attacks(square))
    return {
        "controlled_squares": [chess.square_name(s) for s in squares],
        "attacks": [piece_at(board, s) for s in squares if board.color_at(s) == (not piece.color)],
        "protects": [piece_at(board, s) for s in squares if board.color_at(s) == piece.color],
    }


def ray_motifs(board, origin=None):
    """Find aligned enemy pieces behind a sliding attacker."""
    results = []
    for square, attacker in board.piece_map().items():
        if origin is not None and square != origin:
            continue
        if attacker.piece_type not in DIRECTIONS:
            continue
        for dx, dy in DIRECTIONS[attacker.piece_type]:
            file, rank = chess.square_file(square) + dx, chess.square_rank(square) + dy
            targets = []
            while 0 <= file < 8 and 0 <= rank < 8:
                target_square = chess.square(file, rank)
                target = board.piece_at(target_square)
                if target:
                    if target.color == attacker.color:
                        break
                    targets.append((target_square, target))
                    if len(targets) == 2:
                        break
                file += dx
                rank += dy
            if len(targets) != 2:
                continue
            (front_sq, front), (back_sq, back) = targets
            if back.piece_type == chess.KING and board.is_pinned(back.color, front_sq):
                kind = "absolute_pin"
            elif VALUES[front.piece_type] < VALUES[back.piece_type]:
                kind = "relative_pin_candidate"
            elif VALUES[front.piece_type] > VALUES[back.piece_type]:
                kind = "skewer_candidate"
            else:
                continue
            results.append({"kind": kind, "attacker": piece_at(board, square),
                            "front": piece_at(board, front_sq), "behind": piece_at(board, back_sq)})
    return results


def moved_piece_motifs(board, square):
    piece = board.piece_at(square)
    if not piece:
        return []
    targets = [piece_at(board, s) for s in board.attacks(square)
               if board.color_at(s) == (not piece.color)]
    motifs = ray_motifs(board, square)
    if len(targets) >= 2:
        motifs.append({"kind": "fork_candidate", "attacker": piece_at(board, square), "targets": targets})
    return motifs


def pawn_features(board):
    result = {}
    for colour in (chess.WHITE, chess.BLACK):
        enemy = board.pieces(chess.PAWN, not colour)
        passed = []
        for square in board.pieces(chess.PAWN, colour):
            file, rank = chess.square_file(square), chess.square_rank(square)
            if not any(abs(chess.square_file(e) - file) <= 1 and
                       (chess.square_rank(e) > rank if colour else chess.square_rank(e) < rank)
                       for e in enemy):
                passed.append(chess.square_name(square))
        result[colour_name(colour)] = {"passed_pawns": sorted(passed)}
    return result


def move_delta(board, move, include_replies=True):
    if move not in board.legal_moves:
        raise ValueError("Expected a legal move")
    mover = board.turn
    after = board.copy(stack=False)
    after.push(move)
    before_influence = influence(board, move.from_square)
    after_influence = influence(after, move.to_square)
    old = set(before_influence["controlled_squares"])
    new = set(after_influence["controlled_squares"])
    lost, gained = sorted(old - new), sorted(new - old)
    replies = []
    legal_moves = []
    if include_replies:
        legal_moves = sorted(after.san(reply) for reply in after.legal_moves)
        for reply in after.legal_moves:
            san = after.san(reply)
            capture, check = after.is_capture(reply), after.gives_check(reply)
            next_board = after.copy(stack=False)
            next_board.push(reply)
            motifs = moved_piece_motifs(next_board, reply.to_square)
            destination = chess.square_name(reply.to_square)
            if not (capture or check or motifs or destination in lost):
                continue
            victim = chess.PAWN if after.is_en_passant(reply) else after.piece_type_at(reply.to_square)
            replies.append({"colour": colour_name(not mover), "san": san, "uci": reply.uci(),
                            "captures": chess.piece_name(victim) if capture and victim else None,
                            "check": check, "lands_on_lost_control": destination if destination in lost else None,
                            "attacks_after": influence(next_board, reply.to_square)["attacks"],
                            "motif_candidates": motifs})
        replies.sort(key=lambda r: (not r["check"], not bool(r["captures"]), not bool(r["motif_candidates"]), r["san"]))
    old_pins = {(colour_name(c), chess.square_name(s)) for c in (chess.WHITE, chess.BLACK)
                for s in board.pieces(chess.PAWN, c) | board.pieces(chess.KNIGHT, c) |
                board.pieces(chess.BISHOP, c) | board.pieces(chess.ROOK, c) | board.pieces(chess.QUEEN, c)
                if board.is_pinned(c, s)}
    new_pins = {(colour_name(c), chess.square_name(s)) for c in (chess.WHITE, chess.BLACK)
                for s, p in after.piece_map().items() if p.color == c and p.piece_type != chess.KING
                and after.is_pinned(c, s)}
    old_rays = {repr(item) for item in ray_motifs(board)}
    new_rays = [item for item in ray_motifs(after) if repr(item) not in old_rays]
    return {
        "mover": colour_name(mover), "san": board.san(move), "uci": move.uci(),
        "moving_piece_before": piece_at(board, move.from_square),
        "moving_piece_after": piece_at(after, move.to_square),
        "influence_before": before_influence, "influence_after": after_influence,
        "lost_control": lost, "gained_control": gained,
        "new_absolute_pins": [{"colour": c, "square": s} for c, s in sorted(new_pins - old_pins)],
        "mover_motif_candidates": moved_piece_motifs(after, move.to_square),
        "new_ray_motif_candidates": new_rays,
        "passed_pawns_after": pawn_features(after),
        "legal_opponent_moves": legal_moves, "legal_opponent_candidates": replies,
        "note": "Control and motifs are geometric clues. Legal replies may be unsound; use engine lines to assess them.",
    }


def line_events(fen, moves, limit=6):
    board = chess.Board(fen)
    events = []
    for raw in moves[:limit]:
        try:
            move = chess.Move.from_uci(raw)
        except ValueError:
            break
        if move not in board.legal_moves:
            break
        victim = chess.PAWN if board.is_en_passant(move) else board.piece_type_at(move.to_square)
        facts = {"colour": colour_name(board.turn), "san": board.san(move),
                 "piece": piece_at(board, move.from_square), "to": chess.square_name(move.to_square),
                 "capture": board.is_capture(move),
                 "captured_piece": chess.piece_name(victim) if board.is_capture(move) and victim else None,
                 "check": board.gives_check(move), "castling": board.is_castling(move),
                 "promotion": chess.piece_name(move.promotion) if move.promotion else None}
        board.push(move)
        facts["motif_candidates"] = moved_piece_motifs(board, move.to_square)
        events.append(facts)
    return events
