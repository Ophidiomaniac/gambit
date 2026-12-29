import chess

VALUES = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9}


def phase(board):
    non_pawn = sum(VALUES[p] * len(board.pieces(p, colour))
                   for colour in (chess.WHITE, chess.BLACK)
                   for p in (chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN))
    if non_pawn <= 17:
        return "endgame"
    return "opening" if board.fullmove_number <= 10 else "middlegame"


def loose_target(board):
    # A legal capture of an undefended non-pawn piece is a useful training clue.
    for move in board.legal_moves:
        target = board.piece_at(move.to_square)
        if target and target.color != board.turn and target.piece_type in (
                chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN):
            if not board.is_attacked_by(target.color, move.to_square):
                return chess.square_name(move.to_square)
    return None


def fork_targets(board, move):
    if move not in board.legal_moves:
        return []
    after = board.copy()
    colour = board.turn
    after.push(move)
    targets = []
    for square in after.attacks(move.to_square):
        piece = after.piece_at(square)
        if piece and piece.color != colour and piece.piece_type in (
                chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN, chess.KING):
            targets.append(chess.square_name(square))
    return sorted(targets) if len(targets) >= 2 else []


def clues(board, played, best_uci, inaccurate):
    result = {"phase": phase(board)}
    if not inaccurate:
        return result
    after = board.copy()
    after.push(played)
    target = loose_target(after)
    if target:
        result["undefended_target"] = target
    if best_uci and best_uci != played.uci():
        try:
            best = chess.Move.from_uci(best_uci)
            targets = fork_targets(board, best)
            if targets:
                result["best_move_fork_targets"] = targets
        except ValueError:
            pass
    return result
