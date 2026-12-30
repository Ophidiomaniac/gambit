"""Track pieces that have not moved in a game starting from the normal position."""
import chess


def initial_unmoved(board):
    if board.fen() != chess.Board().fen():
        return None
    return frozenset(board.piece_map())


def advance_unmoved(board, move, unmoved):
    if unmoved is None:
        return None
    remaining = set(unmoved)
    remaining.discard(move.from_square)
    remaining.discard(move.to_square)
    if board.is_castling(move):
        rank = chess.square_rank(move.from_square)
        rook_file = 7 if board.is_kingside_castling(move) else 0
        remaining.discard(chess.square(rook_file, rank))
    return frozenset(remaining)


def unmoved_positions(initial, moves):
    board = initial.copy(stack=False)
    unmoved = initial_unmoved(board)
    positions = []
    for move in moves:
        positions.append(unmoved)
        if move not in board.legal_moves:
            raise ValueError("Illegal move in piece history")
        unmoved = advance_unmoved(board, move, unmoved)
        board.push(move)
    return positions


def history_unmoved(initial_fen, history, expected_fen):
    if initial_fen != chess.STARTING_FEN:
        return None
    board = chess.Board(initial_fen)
    unmoved = initial_unmoved(board)
    try:
        for uci in history:
            move = chess.Move.from_uci(uci)
            if move not in board.legal_moves:
                return None
            unmoved = advance_unmoved(board, move, unmoved)
            board.push(move)
        return unmoved if board.fen() == chess.Board(expected_fen).fen() else None
    except ValueError:
        return None
