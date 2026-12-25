"""Legal immediate tactical opportunities. A legal capture can still be unsound."""
import chess

from ml.coaching.strategy import VALUES, side_name


def material(board, colour):
    return sum(value * (len(board.pieces(piece, colour)) - len(board.pieces(piece, not colour)))
               for piece, value in VALUES.items())


def opportunities(board, limit=4):
    result = []
    for move in board.legal_moves:
        capture, check = board.is_capture(move), board.gives_check(move)
        if not capture and not check:
            continue
        victim = chess.PAWN if board.is_en_passant(move) else board.piece_type_at(move.to_square)
        result.append({"san": board.san(move), "check": check,
                       "captures": chess.piece_symbol(victim) if capture and victim else None,
                       "_priority": (VALUES.get(victim, 0) if capture else 0, int(check))})
    result.sort(key=lambda item: (item["_priority"], item["san"]), reverse=True)
    return [{k: v for k, v in item.items() if k != "_priority"} for item in result[:limit]]


def tactical_state(board):
    pins = {}
    for colour in (chess.WHITE, chess.BLACK):
        pins[side_name(colour)] = [chess.square_name(s) for s in chess.SQUARES
                                  if board.color_at(s) == colour and board.is_pinned(colour, s)]
    return {"side_to_move": side_name(board.turn), "legal_checks_or_captures": opportunities(board),
            "pinned_pieces": pins}


def move_pressure(board, move):
    after = board.copy(stack=False)
    colour = board.turn
    before = material(board, colour)
    after.push(move)
    captures = []
    for reply in after.legal_moves:
        if reply.to_square != move.to_square or not after.is_capture(reply):
            continue
        san = after.san(reply)
        next_board = after.copy(stack=False)
        next_board.push(reply)
        recaptures = [next_board.san(r) for r in next_board.legal_moves
                      if r.to_square == reply.to_square and next_board.is_capture(r)]
        captures.append({"reply": san, "legal_recaptures": recaptures[:4],
                         "material_change_for_mover_after_reply": material(next_board, colour) - before})
    return {"moved_piece_capture_replies": captures, "after": tactical_state(after)}
