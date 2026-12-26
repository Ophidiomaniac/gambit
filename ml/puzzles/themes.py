"""Describe the themes actually present in a verified puzzle line."""
import chess
from ml.tactics.traits import move_traits


def puzzle_themes(fen, solution, initial=()):
    board = chess.Board(fen)
    tags = list(initial)
    def add(tag):
        if tag not in tags: tags.append(tag)
    def material_score(position, colour):
        values = {chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9}
        return sum(value * (len(position.pieces(piece, colour)) - len(position.pieces(piece, not colour)))
                   for piece, value in values.items())
    material = sum(len(board.pieces(p, colour)) * value
                   for colour in (chess.WHITE, chess.BLACK)
                   for p, value in ((chess.KNIGHT, 3), (chess.BISHOP, 3), (chess.ROOK, 5), (chess.QUEEN, 9)))
    add("Endgame" if material <= 18 else "Middlegame")
    if len(solution) >= 5: add("Calculation")
    solver = board.turn
    initial_material = material_score(board, solver)
    solver_capture = False
    for ply, raw in enumerate(solution):
        move = chess.Move.from_uci(raw)
        if move not in board.legal_moves: break
        capture = board.is_capture(move)
        if ply % 2 == 0:
            solver_capture = capture
            if board.is_capture(move) and board.piece_at(move.to_square) and board.is_attacked_by(board.turn, move.to_square) and not board.is_attacked_by(not board.turn, move.to_square):
                add("Hanging piece")
            for tag in move_traits(board, move, solution[ply+1:ply+4]):
                if tag in ("Fork", "Pin", "Skewer", "Discovered attack", "Sacrifice", "Promotion", "Passed pawn"):
                    add(tag)
        elif solver_capture and capture:
            add("Trade")
        board.push(move)
        if board.turn == solver and material_score(board, solver) > initial_material:
            add("Material gain")
        if board.is_checkmate():
            n = ply//2+1
            add("Mate in " + ("one" if n == 1 else "two" if n == 2 else "three or more"))
            add("Checkmate")
            king = board.king(board.turn)
            if king is not None and chess.square_rank(king) == (0 if board.turn else 7):
                if any(board.piece_type_at(sq) in (chess.ROOK, chess.QUEEN) for sq in board.checkers()):
                    add("Back rank")
    return tags
