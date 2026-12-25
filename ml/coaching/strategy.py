"""Board-derived observations for coaching. These are features, not evaluations."""
import chess

VALUES = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9}
CENTRE = (chess.D4, chess.E4, chess.D5, chess.E5)
HOME = {
    chess.WHITE: (chess.B1, chess.C1, chess.F1, chess.G1),
    chess.BLACK: (chess.B8, chess.C8, chess.F8, chess.G8),
}


def side_name(colour):
    return "white" if colour else "black"


def squares(values):
    return sorted(chess.square_name(s) for s in values)


def pawn_features(board, colour):
    pawns = set(board.pieces(chess.PAWN, colour))
    enemy = set(board.pieces(chess.PAWN, not colour))
    files = {chess.square_file(s) for s in pawns}
    islands = sum(f - 1 not in files for f in files)
    isolated, passed = [], []
    for sq in pawns:
        file, rank = chess.square_file(sq), chess.square_rank(sq)
        if not any(abs(chess.square_file(other) - file) == 1 for other in pawns):
            isolated.append(sq)
        if not any(abs(chess.square_file(other) - file) <= 1 and
                   (chess.square_rank(other) > rank if colour else chess.square_rank(other) < rank)
                   for other in enemy):
            passed.append(sq)
    return {"isolated_pawns": squares(isolated), "passed_pawns": squares(passed),
            "pawn_islands": islands}


def snapshot(board):
    result = {}
    for colour in (chess.WHITE, chess.BLACK):
        own_pawns = set(board.pieces(chess.PAWN, colour))
        enemy_pawns = set(board.pieces(chess.PAWN, not colour))
        own_files = {chess.square_file(s) for s in own_pawns}
        enemy_files = {chess.square_file(s) for s in enemy_pawns}
        king = board.king(colour)
        shield, attacked_zone = [], []
        if king is not None:
            rank = chess.square_rank(king) + (1 if colour else -1)
            if 0 <= rank < 8:
                shield = [s for s in own_pawns if chess.square_rank(s) == rank
                          and abs(chess.square_file(s) - chess.square_file(king)) <= 1]
            zone = set(chess.SquareSet(chess.BB_KING_ATTACKS[king])) | {king}
            attacked_zone = [s for s in zone if board.is_attacked_by(not colour, s)]
        activity = {}
        for piece in (chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN):
            for sq in board.pieces(piece, colour):
                # Geometric attacks excluding own occupancy. Pins are not accounted for.
                mobility = sum(not (board.piece_at(t) and board.color_at(t) == colour)
                               for t in board.attacks(sq))
                activity[chess.piece_symbol(piece) + "@" + chess.square_name(sq)] = mobility
        result[side_name(colour)] = {
            "material": {chess.piece_symbol(p): len(board.pieces(p, colour)) for p in VALUES},
            "king": chess.square_name(king) if king is not None else None,
            "king_shield_pawns": squares(shield), "king_zone_attacked_squares": squares(attacked_zone),
            "central_squares_attacked": squares(s for s in CENTRE if board.is_attacked_by(colour, s)),
            "minors_on_home_squares": squares(s for s in HOME[colour]
                if board.piece_at(s) and board.color_at(s) == colour
                and board.piece_type_at(s) in (chess.KNIGHT, chess.BISHOP)),
            "open_files": [chess.FILE_NAMES[f] for f in range(8) if f not in own_files | enemy_files],
            "semi_open_files": [chess.FILE_NAMES[f] for f in range(8) if f not in own_files and f in enemy_files],
            "piece_geometric_mobility": activity, **pawn_features(board, colour),
        }
    return result


def changes(before, after):
    """Report changed features, keeping their original values and units."""
    diff = {}
    for colour in ("white", "black"):
        changed = {key: {"before": value, "after": after[colour][key]}
                   for key, value in before[colour].items() if value != after[colour][key]}
        if changed:
            diff[colour] = changed
    return diff


def continuation(board, moves, limit=6):
    cursor = board.copy(stack=False)
    events = []
    for raw in moves[:limit]:
        try:
            move = chess.Move.from_uci(raw)
        except ValueError:
            break
        if move not in cursor.legal_moves:
            break
        event = {"side": side_name(cursor.turn), "san": cursor.san(move)}
        if cursor.is_capture(move):
            captured = chess.PAWN if cursor.is_en_passant(move) else cursor.piece_type_at(move.to_square)
            event["captures"] = chess.piece_symbol(captured) if captured else "unknown"
        if cursor.gives_check(move):
            event["check"] = True
        if move.promotion:
            event["promotion"] = chess.piece_symbol(move.promotion)
        if cursor.is_castling(move):
            event["castling"] = True
        cursor.push(move)
        events.append(event)
    return events


def compare(board, played, best_uci, reply):
    before = snapshot(board)
    played_board = board.copy(stack=False)
    played_board.push(played)
    played_state = snapshot(played_board)
    result = {"played_changes": changes(before, played_state),
              "played_reply_events": continuation(played_board, reply or [])}
    if best_uci:
        try:
            best = chess.Move.from_uci(best_uci)
        except ValueError:
            best = None
        if best in board.legal_moves:
            best_board = board.copy(stack=False)
            best_board.push(best)
            best_state = snapshot(best_board)
            result["best_move"] = board.san(best)
            result["best_changes"] = changes(before, best_state)
            result["best_vs_played"] = changes(played_state, best_state)
    return result
