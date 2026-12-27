"""Guided, board-based notation examples."""
import chess
from functools import lru_cache
from ml.notation.exercises import describe, move_kind


def after(sequence):
    board = chess.Board()
    for san in sequence.split():
        board.push_san(san)
    return board


def step(board, text, focus=None, arrow=None):
    return {"fen": board.fen(), "text": text, "focus": focus, "arrow": arrow}


def square_example(square, note):
    board = chess.Board("8/8/8/8/8/8/8/8 w - - 0 1")
    file, rank = square
    return {"title": square, "steps": [
        step(board, f"Find the {file}-file along the bottom. Files run a to h from White's left to right.", file + "1"),
        step(board, f"Now count up to rank {rank} on the side. Ranks run 1 to 8 from White's side.", "a" + rank),
        step(board, f"The intersection is {square}. {note}", square),
    ]}


def move_example(board, san, note):
    move = board.parse_san(san)
    origin, dest = chess.square_name(move.from_square), chess.square_name(move.to_square)
    piece = chess.piece_name(board.piece_type_at(move.from_square))
    side = "White" if board.turn else "Black"
    result = board.copy(stack=False)
    result.push(move)
    return {"title": san, "steps": [
        step(board, f"{side} is to move. In {san}, look for the {piece} on {origin}. {note}", origin),
        step(board, f"To play {san}, move the {piece} from {origin} to {dest}. {describe(board, move, san, move_kind(board, move, san))}",
             dest, move.uci()),
        step(result, f"Here is the position after {san}. The move is complete and the turn changes.", dest),
    ]}


def sequence_example(moves):
    board = chess.Board()
    steps = []
    for san in moves.split():
        move = board.parse_san(san)
        side = "White" if board.turn else "Black"
        origin, dest = chess.square_name(move.from_square), chess.square_name(move.to_square)
        detail = describe(board, move, san, move_kind(board, move, san))
        steps.append(step(board, f"{side} plays {san}. {detail}", origin, move.uci()))
        board.push(move)
    steps.append(step(board, "The sequence is complete. Read each move in order and keep track of whose turn it is."))
    return {"title": moves, "steps": steps}


@lru_cache(maxsize=1)
def tutorial():
    special = [
        ("4k3/8/8/8/8/8/8/1N2KN2 w - - 0 1", "Nbd2", "The b identifies the knight on the b-file."),
        ("7k/3B4/8/8/8/3B4/8/4K3 w - - 0 1", "B3f5", "The 3 identifies the bishop on rank 3."),
        (after("e4 e5 Nf3 Nc6 Bc4 Nf6").fen(), "O-O", "Castling moves the king and rook together."),
        ("7k/P7/6K1/8/8/8/8/8 w - - 0 1", "a8=Q+", "The =Q means the pawn becomes a queen."),
        ("4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 2", "exd6", "This is en passant. The captured pawn is removed from d5."),
    ]
    checks = [
        (after("e4 d5").fen(), "exd5", "The pawn's starting file appears before x."),
        (after("e4 f6").fen(), "Qh5+", "The + means the queen gives check."),
        (after("e4 e5 Bc4 Nc6 Qh5 Nf6").fen(), "Qxf7#", "The # means checkmate."),
        (after("e4 e5 Nf3 Nc6 Bb5").fen(), "a6", "A pawn move has no piece letter."),
        (after("e4 e5 Nf3 Nc6 Bc4 Nf6 Ng5").fen(), "d5", "Read the destination square even when no letter is shown."),
    ]
    basic = [
        (chess.STARTING_FEN, "Nf3", "N stands for knight."),
        (chess.STARTING_FEN, "e4", "A pawn move has no piece letter."),
        (after("e4 e5").fen(), "Bc4", "B stands for bishop."),
        (after("e4 e5").fen(), "Nc3", "Look for a knight that can reach c3."),
        (after("Nf3 Nf6").fen(), "d4", "The pawn on d2 can advance to d4."),
    ]
    sections = [
        {"title": "Board coordinates", "examples": [square_example(s, n) for s, n in (
            ("e4", "This is one of the central squares."), ("e1", "This is White's starting king square."),
            ("a8", "This is the upper-left corner from White's view."),
            ("h1", "This is the lower-right corner from White's view."),
            ("c6", "Try reading the file first, then the rank."))]},
        {"title": "Basic moves", "examples": [move_example(chess.Board(f), san, note) for f, san, note in basic]},
        {"title": "Checks and captures", "examples": [move_example(chess.Board(f), san, note) for f, san, note in checks]},
        {"title": "Special notation", "examples": [move_example(chess.Board(f), san, note) for f, san, note in special]},
        {"title": "Move sequences", "examples": [sequence_example(s) for s in (
            "e4 e5 Nf3", "d4 d5 c4 e6 Nc3", "e4 c5 Nf3 d6 d4",
            "e4 e5 Nf3 Nc6 Bb5", "d4 Nf6 c4 g6 Nc3")]},
    ]
    return {"sections": sections}
