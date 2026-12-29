"""Board-grounded annotations for the authored exchange examples."""
import chess
from ml.learning.exchange_theory import THEORY

VALUES = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9}
NAMES = {chess.PAWN: "pawn", chess.KNIGHT: "knight", chess.BISHOP: "bishop",
         chess.ROOK: "rook", chess.QUEEN: "queen", chess.KING: "king"}


def side_name(side):
    return "White" if side else "Black"


def balance(board, side):
    return sum(v * (len(board.pieces(k, side)) - len(board.pieces(k, not side)))
               for k, v in VALUES.items())


def describe_line(frames):
    root = chess.Board(frames[0]["fen"])
    end = chess.Board(frames[-1]["fen"])
    side = root.turn
    first = frames[1]
    move = chess.Move.from_uci(first["uci"])
    piece = root.piece_at(move.from_square)
    text = (f"{side_name(side)} plays {first['san']}, moving the {NAMES[piece.piece_type]} "
            f"from {chess.square_name(move.from_square)} to {chess.square_name(move.to_square)}.")
    captures = []
    board = root.copy()
    for frame in frames[1:]:
        m = chess.Move.from_uci(frame["uci"])
        if board.is_capture(m):
            captures.append(f"{side_name(board.turn)} {frame['san']}")
        board.push(m)
    if captures:
        text += " Captures in order: " + ", ".join(captures) + "."
    delta = balance(end, side) - balance(root, side)
    if delta:
        text += (f" In this line {side_name(side)} "
                 f"{'gains' if delta > 0 else 'gives up'} material worth {abs(delta)} "
                 f"{'pawn' if abs(delta) == 1 else 'pawns'} relative to the start.")
    else:
        text += " The material balance is unchanged at the end of the shown line."
    return text


def read_position(frames, question, group):
    board = chess.Board(frames[0]["fen"])
    side = board.turn
    king = board.king(side)
    threatened = []
    for square, piece in sorted(board.piece_map().items()):
        if piece.color == side and board.is_attacked_by(not side, square):
            threatened.append(f"{NAMES[piece.piece_type]} on {chess.square_name(square)}")
    text = f"{side_name(side)} to move. "
    if threatened:
        text += "Enemy pieces attack the " + ", ".join(threatened[:4]) + ". Check whether each attack is legal and dangerous. "
    else:
        text += "No friendly piece is directly attacked on its square. Look for a tactical reason to change the position. "
    if king is not None:
        text += f"Start by checking the king on {chess.square_name(king)}. "
    return text + "Ask yourself: " + question


def step(title, body, line):
    return {"title": title, "body": body, "line": line}


def theory_steps(group, root):
    return [step(title, body, root[:1]) for title, body in THEORY[group]]


def worked_steps(group, case, line, alternative):
    title, _, _, _, why, contrast, question, _ = case
    from ml.curriculum.screened import line_review
    main_review = line_review("concept", "exchange-workshop", line)
    alternate_review = line_review("concept", "exchange-workshop", alternative)
    return [
        step("Read the position", read_position(line, question, group), line[:1]),
        step("Study the decision", why + " " + describe_line(line) + main_review, line),
        step("Compare the alternative", contrast + " " + describe_line(alternative) + alternate_review, alternative),
        step("Takeaway", THEORY[group][-1][1], line[:1]),
    ]
