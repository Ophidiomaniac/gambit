"""Readable facts about actual moves, derived from the board."""
import chess

from ml.coaching.strategy import side_name
from ml.coaching.pressure import material


def describe_move(board, move):
    piece = board.piece_at(move.from_square)
    if not piece or move not in board.legal_moves:
        return {}
    after = board.copy(stack=False)
    after.push(move)
    targets = []
    for sq in after.attacks(move.to_square):
        target = after.piece_at(sq)
        if target and target.color != piece.color:
            targets.append({"piece": chess.piece_name(target.piece_type), "square": chess.square_name(sq),
                            "defenders": [chess.square_name(s) for s in after.attackers(target.color, sq)]})
    result = {"san": board.san(move), "side": side_name(piece.color), "piece": chess.piece_name(piece.piece_type),
              "from": chess.square_name(move.from_square), "to": chess.square_name(move.to_square),
              "attacks_enemy_pieces_after": sorted(targets, key=lambda t: t["square"]),
              "gives_check": after.is_check(), "checkmate": after.is_checkmate(),
              "material_change_for_mover": material(after, piece.color) - material(board, piece.color)}
    if board.is_capture(move):
        victim = chess.PAWN if board.is_en_passant(move) else board.piece_type_at(move.to_square)
        result["captures"] = chess.piece_name(victim) if victim else "unknown"
    if board.is_castling(move):
        result["castling"] = True
    return result
