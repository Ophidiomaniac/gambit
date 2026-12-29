"""Board-derived move themes. Multiple themes may apply to one move."""
import chess
from functools import lru_cache

VALUES = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9, chess.KING: 100}
TRAITS = ("Fork", "Pin", "Skewer", "Discovered attack", "Sacrifice", "Check", "Capture",
          "Castling", "Promotion", "Passed pawn", "Development", "Central control", "Quiet move",
          "Hanging piece", "Loose piece", "King exposed", "Double check", "Discovered check",
          "Pawn break", "Rook on open file", "Rook on semi-open file", "Outpost",
          "Defends a piece", "Doubled pawns", "Isolated pawn")


def move_traits(board, move, continuation=()):
    if move not in board.legal_moves:
        return []
    side = board.turn
    piece = board.piece_type_at(move.from_square)
    capture, check, castle = board.is_capture(move), board.gives_check(move), board.is_castling(move)
    after = board.copy(stack=False)
    after.push(move)
    tags = set()
    targets = [sq for sq in after.attacks(move.to_square) if after.color_at(sq) == (not side)
               and after.piece_type_at(sq) in (chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN, chess.KING)]
    if len(targets) >= 2:
        tags.add("Fork")
    for sq in chess.SQUARES:
        if after.color_at(sq) == (not side) and after.is_pinned(not side, sq) and not board.is_pinned(not side, sq):
            tags.add("Pin")
    # A sliding attack on a more valuable front piece with a second enemy behind it.
    if piece in (chess.BISHOP, chess.ROOK, chess.QUEEN):
        for target in targets:
            dx = chess.square_file(target) - chess.square_file(move.to_square)
            dy = chess.square_rank(target) - chess.square_rank(move.to_square)
            if not dx and not dy:
                continue
            sx, sy = (dx > 0) - (dx < 0), (dy > 0) - (dy < 0)
            x, y = chess.square_file(target) + sx, chess.square_rank(target) + sy
            while 0 <= x < 8 and 0 <= y < 8:
                sq = chess.square(x, y)
                if after.piece_at(sq):
                    if after.color_at(sq) != side and VALUES[after.piece_type_at(target)] > VALUES[after.piece_type_at(sq)]:
                        tags.add("Skewer")
                    break
                x, y = x + sx, y + sy
    for sq in after.pieces(chess.BISHOP, side) | after.pieces(chess.ROOK, side) | after.pieces(chess.QUEEN, side):
        if sq == move.to_square or after.color_at(sq) != side or board.color_at(sq) != side:
            continue
        if after.piece_type_at(sq) not in (chess.BISHOP, chess.ROOK, chess.QUEEN):
            continue
        if any(after.color_at(t) == (not side) and board.color_at(t) == (not side)
               and t in after.attacks(sq) and t not in board.attacks(sq) for t in chess.SQUARES):
            tags.add("Discovered attack")
    if continuation:
        try:
            cursor = after.copy(stack=False)
            reply = chess.Move.from_uci(continuation[0])
            if reply in cursor.legal_moves and cursor.is_capture(reply) and reply.to_square == move.to_square and VALUES.get(piece, 0) >= 3:
                def balance(position):
                    return sum(value * (len(position.pieces(p, side)) - len(position.pieces(p, not side)))
                               for p, value in VALUES.items())
                initial = balance(board)
                for raw in continuation[:3]:
                    candidate = chess.Move.from_uci(raw)
                    if candidate not in cursor.legal_moves: break
                    cursor.push(candidate)
                if balance(cursor) <= initial - 2:
                    tags.add("Sacrifice")
                    tags.add("Hanging piece")
        except ValueError:
            pass
    if continuation:
        try:
            reply = chess.Move.from_uci(continuation[0])
            if reply in after.legal_moves:
                threatened = after.copy(stack=False)
                threatened.push(reply)
                if threatened.is_check():
                    tags.add("King exposed")
                for sq in chess.SQUARES:
                    if sq == move.to_square or threatened.color_at(sq) != side:
                        continue
                    value = VALUES.get(threatened.piece_type_at(sq), 0)
                    attackers = len(threatened.attackers(not side, sq))
                    defenders = len(threatened.attackers(side, sq))
                    if value >= 3 and attackers > defenders:
                        tags.add("Loose piece")
                        break
        except ValueError:
            pass
    if check:
        if len(after.checkers()) >= 2:
            tags.add("Double check")
        if after.king(not side) not in after.attacks(move.to_square):
            tags.add("Discovered check")
    if piece == chess.PAWN:
        file = chess.square_file(move.to_square)
        if not capture and any(after.color_at(sq) == (not side) and after.piece_type_at(sq) == chess.PAWN
                               for sq in after.attacks(move.to_square)):
            tags.add("Pawn break")
        file_pawns = [sq for sq in after.pieces(chess.PAWN, side) if chess.square_file(sq) == file]
        before_file = chess.square_file(move.from_square)
        if len(file_pawns) >= 2 and before_file != file:
            tags.add("Doubled pawns")
        def isolated(position, square):
            return not any(abs(chess.square_file(p) - chess.square_file(square)) == 1
                           for p in position.pieces(chess.PAWN, side))
        if isolated(after, move.to_square) and not isolated(board, move.from_square):
            tags.add("Isolated pawn")
    if piece == chess.ROOK:
        file = chess.square_file(move.to_square)
        own = any(chess.square_file(sq) == file for sq in after.pieces(chess.PAWN, side))
        enemy = any(chess.square_file(sq) == file for sq in after.pieces(chess.PAWN, not side))
        if not own:
            tags.add("Rook on semi-open file" if enemy else "Rook on open file")
    if piece in (chess.KNIGHT, chess.BISHOP):
        rank = chess.square_rank(move.to_square)
        supported = any(after.piece_type_at(sq) == chess.PAWN and after.color_at(sq) == side
                        for sq in after.attackers(side, move.to_square))
        can_challenge = any(abs(chess.square_file(sq) - chess.square_file(move.to_square)) == 1
                            and (chess.square_rank(sq) > rank if side else chess.square_rank(sq) < rank)
                            for sq in after.pieces(chess.PAWN, not side))
        if (rank >= 4 if side else rank <= 3) and supported and not can_challenge:
            tags.add("Outpost")
    if any(after.color_at(sq) == side and after.piece_type_at(sq) in
           (chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN)
           and after.is_attacked_by(not side, sq) and not board.is_attacked_by(side, sq)
           for sq in after.attacks(move.to_square)):
        tags.add("Defends a piece")
    if check: tags.add("Check")
    if capture: tags.add("Capture")
    if castle: tags.add("Castling")
    if move.promotion: tags.add("Promotion")
    if piece in (chess.KNIGHT, chess.BISHOP) and chess.square_rank(move.from_square) == (0 if side else 7):
        tags.add("Development")
    if piece == chess.PAWN:
        file = chess.square_file(move.to_square)
        rank = chess.square_rank(move.to_square)
        enemies = after.pieces(chess.PAWN, not side)
        if not any(abs(chess.square_file(s)-file) <= 1 and
                   (chess.square_rank(s) > rank if side else chess.square_rank(s) < rank) for s in enemies):
            tags.add("Passed pawn")
    if any(after.is_attacked_by(side, sq) and not board.is_attacked_by(side, sq)
           for sq in (chess.D4, chess.E4, chess.D5, chess.E5)):
        tags.add("Central control")
    if not check and not capture and not castle and not move.promotion:
        tags.add("Quiet move")
    return [tag for tag in TRAITS if tag in tags]


@lru_cache(maxsize=20000)
@lru_cache(maxsize=8192)
def stored_traits(fen, uci, continuation=""):
    try:
        return tuple(move_traits(chess.Board(fen), chess.Move.from_uci(uci), continuation.split()))
    except ValueError:
        return ()
