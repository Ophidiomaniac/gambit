"""Generated, legal positions for notation recognition. No engine is required."""
import hashlib
import math
import random
import re
from collections import defaultdict
from functools import lru_cache

import chess

KINDS = ("square", "move", "capture", "check", "mate", "disambiguation", "castle", "promotion", "en_passant")
SPECIAL = (
    "4k3/8/8/8/8/8/8/1N2KN2 w - - 0 1",
    "4k3/8/8/8/8/1N6/8/1N2K3 w - - 0 1",
    "7k/3B4/8/8/8/3B4/8/4K3 w - - 0 1",
    "4k3/8/8/8/8/8/3PP3/4K1N1 w - - 0 1",
    "7k/5Q2/6K1/8/8/8/8/8 w - - 0 1",
    "r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1",
    "7k/P7/6K1/8/8/8/8/8 w - - 0 1",
    "4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 2",
)
OPENINGS = (
    "e4 e5 Nf3 Nc6 Bb5 a6 Ba4 Nf6 O-O Be7",
    "d4 d5 c4 e6 Nc3 Nf6 Bg5 Be7 e3 O-O",
    "e4 c5 Nf3 d6 d4 cxd4 Nxd4 Nf6 Nc3 a6",
    "d4 Nf6 c4 g6 Nc3 Bg7 e4 d6 Nf3 O-O",
    "e4 e6 d4 d5 Nc3 Nf6 Bg5 Be7",
    "e4 e5 Nf3 Nc6 Bc4 Bc5 c3 Nf6 d3 d6",
    "d4 d5 Bf4 Nf6 e3 c5 c3 Nc6 Nf3",
)


def fingerprint(exercise):
    return hashlib.sha256(("|".join((exercise["kind"], exercise["fen"], exercise["answer"]))).encode()).hexdigest()


def describe(board, move, san, kind):
    piece = chess.piece_name(board.piece_type_at(move.from_square))
    origin, dest = chess.square_name(move.from_square), chess.square_name(move.to_square)
    if kind == "castle":
        return "Castle " + ("kingside" if board.is_kingside_castling(move) else "queenside") + \
            ". The king moves two squares toward the rook, and the rook moves beside it."
    text = f"Move the {piece} from {origin} to {dest}."
    if board.is_en_passant(move):
        text += " The pawn captures en passant."
    elif board.is_capture(move):
        text += " The x means it captures a piece."
    if move.promotion:
        text += f" The pawn promotes to a {chess.piece_name(move.promotion)}."
    if san.endswith("#"):
        text += " The # means checkmate."
    elif san.endswith("+"):
        text += " The + means check."
    if kind == "disambiguation":
        text += " The extra file or rank identifies which matching piece moves."
    return text


def move_kind(board, move, san):
    if board.is_castling(move): return "castle"
    if move.promotion: return "promotion"
    if board.is_en_passant(move): return "en_passant"
    if san.endswith("#"): return "mate"
    if san.endswith("+"): return "check"
    if re.match(r"^[KQRBN][a-h1-8]x?[a-h][1-8]", san): return "disambiguation"
    if board.is_capture(move): return "capture"
    return "move"


def positions(rng):
    for fen in SPECIAL:
        board = chess.Board(fen)
        if board.is_valid():
            yield board
            yield board.mirror()
    # Sparse boards isolate the piece or coordinate being taught.
    for _ in range(180):
        for attempt in range(100):
            b = chess.Board.empty()
            squares = rng.sample(list(chess.SQUARES), 4)
            b.set_piece_at(squares[0], chess.Piece(chess.KING, chess.WHITE))
            b.set_piece_at(squares[1], chess.Piece(chess.KING, chess.BLACK))
            for sq in squares[2:2 + rng.choice((0, 1, 1, 2))]:
                pt = rng.choice((chess.PAWN, chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN))
                b.set_piece_at(sq, chess.Piece(pt, rng.choice((chess.WHITE, chess.BLACK))))
            b.turn = rng.choice((chess.WHITE, chess.BLACK))
            if b.is_valid() and any(b.legal_moves):
                yield b
                break
    # Legal playouts provide progressively fuller, realistic board geometry.
    for i in range(35):
        b = chess.Board()
        for san in OPENINGS[i % len(OPENINGS)].split():
            b.push_san(san)
        for ply in range(32):
            if b.is_game_over(): break
            if ply % 3 == 0:
                yield b.copy(stack=False)
            moves = list(b.legal_moves)
            captures = [m for m in moves if b.is_capture(m)]
            move = rng.choice(captures if captures and rng.random() < .28 else moves)
            b.push(move)


@lru_cache(maxsize=1)
def bank():
    rng = random.Random(40219)
    by_kind = defaultdict(list)
    seen = set()
    offsets = {"move": 40, "capture": 180, "check": 280, "mate": 400,
               "disambiguation": 500, "castle": 220, "promotion": 450, "en_passant": 550}
    def add(ex):
        key = fingerprint(ex)
        if key not in seen:
            seen.add(key)
            by_kind[ex["kind"]].append(ex)
    for b in positions(rng):
        fen = b.fen()
        density = len(b.piece_map())
        complexity = max(0, density - 3) * 36
        squares = rng.sample(list(chess.SQUARES), 3)
        if b.piece_map():
            squares.append(rng.choice(list(b.piece_map())))
        for sq in squares:
            name = chess.square_name(sq)
            add({"kind": "square", "fen": fen, "prompt": name, "answer": name,
                 "difficulty": complexity, "explanation": f"{name} is file {name[0]}, rank {name[1]}."})
        grouped = defaultdict(list)
        for move in b.legal_moves:
            san = b.san(move)
            grouped[move_kind(b, move, san)].append((move, san))
        for kind, options in grouped.items():
            for move, san in rng.sample(options, min(2, len(options))):
                add({"kind": kind, "fen": fen, "prompt": san, "answer": move.uci(),
                     "difficulty": complexity + offsets[kind],
                     "explanation": describe(b, move, san, kind)})
    return dict(by_kind)


def choose(rating, counts, rng=None):
    rng = rng or random.SystemRandom()
    r = max(0, rating)
    pools = bank()
    weights = {
        "square": max(.015, 1.6 - r / 400), "move": 1.25,
        "capture": .04 + min(1, r / 700),
        "check": .03 + min(1, r / 850),
        "mate": .025 + min(1, r / 1100),
        "disambiguation": .015 + min(1, r / 1000),
        "castle": .025 + min(.55, r / 1400),
        "promotion": .015 + min(.55, r / 1600),
        "en_passant": .01 + min(.4, r / 1800),
    }
    kinds = [k for k in KINDS if pools.get(k)]
    kind = rng.choices(kinds, weights=[weights[k] for k in kinds], k=1)[0]
    pool = pools[kind]
    target = min(1700, r * .8)
    spread = 210 + min(r, 2500) * .10
    weights = []
    for ex in pool:
        distance = abs(ex["difficulty"] - target)
        repeat = counts.get(fingerprint(ex), 0)
        common = 1.35 if ex["prompt"] in {"e4", "d4", "Nf3", "Nc3", "e5", "d5", "e1", "e2", "e7", "e8"} else 1
        weights.append(common * math.exp(-distance / spread) / (1 + .8 * repeat) ** .7)
    return rng.choices(pool, weights=weights, k=1)[0]


def time_limit(rating):
    # The first 600 points are untimed. Later limits shorten gradually to 4 seconds.
    if rating < 600: return None
    return round(max(4, 10 - max(0, rating - 1200) / 300))


def score(rating, difficulty, elapsed_ms, limit, correct, repeats, learner_moves=1):
    seconds = max(0, elapsed_ms) / 1000
    if not correct:
        overtime = max(0, seconds - limit) if limit is not None else 0
        return -6 - min(25, math.ceil(overtime * 1.5))
    if limit is None:
        gain = round(7 * max(0, 1 - seconds / (25 * max(1, learner_moves))))
    elif seconds > limit:
        return -min(25, max(1, math.ceil((seconds - limit) * 1.5)))
    else:
        gain = 5 + round(4 * max(0, 1 - seconds / limit))
    # Slightly reward harder positions, while keeping every gain below ten.
    gain = min(9, max(0, gain + (1 if difficulty > max(0, rating) + 200 else 0)))
    return round(gain / (1 + .45 * repeats))
