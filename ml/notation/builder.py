"""Build a notation exercise from a board and, when appropriate, a preferred line."""
import chess

from ml.notation.exercises import choose, describe, move_kind
from ml.notation.engine import preferred_line


def pool_key(exercise):
    marker = "square|" + exercise["prompt"] if exercise["kind"] == "square" else "moves"
    import hashlib
    return hashlib.sha256(("|".join(exercise["fen"].split()[:4]) + "|" + marker).encode()).hexdigest()


def solver_count(rating, rng):
    # Even beginners sometimes get two learner moves. Mix adjacent lengths
    # gradually as rating grows, with no abrupt unlock for sequences.
    target = min(5, 1.35 + max(0, rating) / 600)
    lower = int(target)
    return min(5, lower + int(rng.random() < target - lower))


def build(rating, rng):
    seed = choose(rating, {}, rng)
    if seed["kind"] == "square":
        return {**seed, "moves": [], "sans": [seed["prompt"]]}
    board = chess.Board(seed["fen"])
    count = solver_count(max(0, rating), rng)
    use_engine = count > 1 or rating >= 500 or len(board.piece_map()) > 5
    moves = list(preferred_line(board.fen()))[:2 * count - 1] if use_engine else [seed["answer"]]
    if not moves:
        raise ValueError("No playable continuation")
    # End on a learner move, including when the engine's line ends early.
    if len(moves) % 2 == 0:
        moves.pop()
    sans, explanations = [], []
    first_kind = "move"
    for i, uci in enumerate(moves):
        move = chess.Move.from_uci(uci)
        if move not in board.legal_moves:
            raise ValueError("Invalid engine continuation")
        san = board.san(move)
        kind = move_kind(board, move, san)
        if i == 0: first_kind = kind
        sans.append(san)
        if i % 2 == 0:
            explanations.append(describe(board, move, san, kind))
        board.push(move)
    return {"kind": "sequence" if len(moves) > 1 else first_kind, "fen": seed["fen"],
            "prompt": " ".join(sans), "answer": moves[0], "moves": moves, "sans": sans,
            "difficulty": seed["difficulty"] + 80 * (len(moves) // 2),
            "explanation": " ".join(explanations), "engine_selected": use_engine}
