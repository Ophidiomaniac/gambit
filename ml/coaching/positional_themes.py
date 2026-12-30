"""Contextual positional observations for the board coach.

Only newly created features are reported. Tactical exchanges and threats are
handled separately by the board lesson's legal-move and exchange checks.
"""
import chess
from ml.coaching.board_phrases import narrate


def positional_themes(before, after, move):
    side = before.turn
    src, dst = move.from_square, move.to_square
    piece = before.piece_type_at(src)
    results = []

    def phrase(kind, **values):
        return narrate("pos_" + kind, src * 64 + dst + int(side), **values)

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
        add("Castling", phrase("castle", wing=wing, square=chess.square_name(rook_to)),
            [dst, rook_to], [(rook_from, rook_to, "move")], (dst, "castle"))

    if not after.is_checkmate() and after.is_check():
        king = after.king(not side)
        checkers = list(after.checkers())
        if len(checkers) > 1:
            add("Double check", phrase("double_check"),
                checkers + [king], [(s, king, "attack") for s in checkers], (king, "double_check"))
        elif checkers and checkers[0] != dst and not before.is_castling(move):
            checker = checkers[0]
            add("Discovered check",
                phrase("discovered_check", piece=chess.piece_name(after.piece_type_at(checker)), square=chess.square_name(checker)),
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
            phrase("rook_file", square=chess.square_name(rook), file_type=("an open file" if current == "open" else "a semi-open file")),
            [rook], [(rook, end, "control")], (rook, "file"))

    if piece == chess.PAWN and not move.promotion:
        if passed(after, dst) and (not passed(before, src) or src != dst):
            add("Passed pawn", phrase("passed", square=chess.square_name(dst)),
                [dst], [(src, dst, "move")], (dst, "passed"))
        enemy_pawns = [s for s in after.attacks(dst)
                       if after.piece_at(s) == chess.Piece(chess.PAWN, not side)]
        if not before.is_capture(move) and enemy_pawns:
            add("Pawn break", phrase("break", targets=("pawn on " if len(enemy_pawns) == 1 else "pawns on ") +
                " and ".join(chess.square_name(s) for s in sorted(enemy_pawns))),
                [dst] + enemy_pawns, [(dst, s, "attack") for s in enemy_pawns], (dst, "break"))
        file = chess.square_file(dst)
        own = list(after.pieces(chess.PAWN, side))
        same = [s for s in own if chess.square_file(s) == file]
        if chess.square_file(src) != file and len(same) > 1:
            add("Doubled pawns", phrase("doubled", file=chess.FILE_NAMES[file]),
                same, [(src, dst, "move")], (dst, "pawns"))
        def isolated(board, square):
            return not any(abs(chess.square_file(p) - chess.square_file(square)) == 1
                           for p in board.pieces(chess.PAWN, side))
        if isolated(after, dst) and not isolated(before, src):
            add("Isolated pawn", phrase("isolated", square=chess.square_name(dst)),
                [dst], [(src, dst, "move")], (dst, "pawns"))

    if piece in (chess.KNIGHT, chess.BISHOP):
        rank, file = chess.square_rank(dst), chess.square_file(dst)
        support = [s for s in after.attackers(side, dst)
                   if after.piece_at(s) == chess.Piece(chess.PAWN, side)]
        challengers = [s for s in after.pieces(chess.PAWN, not side)
                       if abs(chess.square_file(s) - file) == 1 and
                       (chess.square_rank(s) > rank if side else chess.square_rank(s) < rank)]
        if (rank >= 4 if side else rank <= 3) and support and not challengers:
            add("Outpost", phrase("outpost", piece=chess.piece_name(piece), square=chess.square_name(dst)),
                [dst] + support, [(s, dst, "defend") for s in support], (dst, "outpost"))
    return results
