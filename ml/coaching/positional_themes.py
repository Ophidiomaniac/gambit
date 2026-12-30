"""Contextual positional observations for the board coach.

Only newly created features are reported. Tactical exchanges and threats are
handled separately by the board lesson's legal-move and exchange checks.
"""
import chess


def positional_themes(before, after, move):
    side = before.turn
    src, dst = move.from_square, move.to_square
    piece = before.piece_type_at(src)
    results = []

    def add(label, text, squares=(), arrows=(), marker=None):
        results.append({"theme": label, "text": text, "squares": list(squares),
                        "arrows": list(arrows), "marker": marker})

    def passed(board, square):
        file, rank = chess.square_file(square), chess.square_rank(square)
        return not any(abs(chess.square_file(p) - file) <= 1 and
                       (chess.square_rank(p) > rank if side else chess.square_rank(p) < rank)
                       for p in board.pieces(chess.PAWN, not side))

    def file_type(board, file):
        own = any(chess.square_file(p) == file for p in board.pieces(chess.PAWN, side))
        enemy = any(chess.square_file(p) == file for p in board.pieces(chess.PAWN, not side))
        return "closed" if own else "semi-open" if enemy else "open"

    if before.is_castling(move):
        rank = 0 if side else 7
        rook_from = chess.square(7 if chess.square_file(dst) == 6 else 0, rank)
        rook_to = chess.square(5 if chess.square_file(dst) == 6 else 3, rank)
        wing = "kingside" if chess.square_file(dst) == 6 else "queenside"
        add("Castling", f"Castling {wing} brings the rook to {chess.square_name(rook_to)}.",
            [dst, rook_to], [(rook_from, rook_to, "move")], (dst, "castle"))

    if not after.is_checkmate() and after.is_check():
        king = after.king(not side)
        checkers = list(after.checkers())
        if len(checkers) > 1:
            add("Double check", "Two pieces give check to the king at once.",
                checkers + [king], [(s, king, "attack") for s in checkers], (king, "double_check"))
        elif checkers and checkers[0] != dst and not before.is_castling(move):
            checker = checkers[0]
            add("Discovered check",
                f"Moving the piece opens a check from the {chess.piece_name(after.piece_type_at(checker))} on {chess.square_name(checker)}.",
                [checker, king], [(checker, king, "attack")], (checker, "discovered"))

    for rook in sorted(after.pieces(chess.ROOK, side)):
        file = chess.square_file(rook)
        current = file_type(after, file)
        previous = file_type(before, file)
        if current == "closed" or (rook != dst and current == previous):
            continue
        if rook == dst and piece != chess.ROOK and not before.is_castling(move):
            continue
        direction = 8 if side else -8
        reachable = [s for s in after.attacks(rook) if chess.square_file(s) == file]
        if not reachable:
            continue
        end = max(reachable, key=lambda s: (s - rook) * direction)
        # Show the file only as far as the rook can actually see.
        add("Rook on " + current + " file",
            f"The rook on {chess.square_name(rook)} has a {current} file.",
            [rook], [(rook, end, "control")], (rook, "file"))

    if piece == chess.PAWN and not move.promotion:
        if passed(after, dst) and (not passed(before, src) or src != dst):
            add("Passed pawn", f"The pawn on {chess.square_name(dst)} is passed.",
                [dst], [(src, dst, "move")], (dst, "passed"))
        enemy_pawns = [s for s in after.attacks(dst)
                       if after.piece_at(s) == chess.Piece(chess.PAWN, not side)]
        if not before.is_capture(move) and enemy_pawns:
            add("Pawn break", "The pawn challenges the " +
                ("pawn on " if len(enemy_pawns) == 1 else "pawns on ") +
                " and ".join(chess.square_name(s) for s in sorted(enemy_pawns)) + ".",
                [dst] + enemy_pawns, [(dst, s, "attack") for s in enemy_pawns], (dst, "break"))
        file = chess.square_file(dst)
        own = list(after.pieces(chess.PAWN, side))
        same = [s for s in own if chess.square_file(s) == file]
        if chess.square_file(src) != file and len(same) > 1:
            add("Doubled pawns", f"The move doubles the pawns on the {chess.FILE_NAMES[file]}-file.",
                same, [(src, dst, "move")], (dst, "pawns"))
        def isolated(board, square):
            return not any(abs(chess.square_file(p) - chess.square_file(square)) == 1
                           for p in board.pieces(chess.PAWN, side))
        if isolated(after, dst) and not isolated(before, src):
            add("Isolated pawn", f"The pawn on {chess.square_name(dst)} is now isolated.",
                [dst], [(src, dst, "move")], (dst, "pawns"))

    if piece in (chess.KNIGHT, chess.BISHOP):
        rank, file = chess.square_rank(dst), chess.square_file(dst)
        support = [s for s in after.attackers(side, dst)
                   if after.piece_at(s) == chess.Piece(chess.PAWN, side)]
        challengers = [s for s in after.pieces(chess.PAWN, not side)
                       if abs(chess.square_file(s) - file) == 1 and
                       (chess.square_rank(s) > rank if side else chess.square_rank(s) < rank)]
        if (rank >= 4 if side else rank <= 3) and support and not challengers:
            add("Outpost", f"The {chess.piece_name(piece)} has an outpost on {chess.square_name(dst)}, supported by a pawn and cannot be challenged by an enemy pawn.",
                [dst] + support, [(s, dst, "defend") for s in support], (dst, "outpost"))
    return results
