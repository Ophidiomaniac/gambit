"""Generate original, engine-verified tactical positions into the database.

Run with DATABASE_URL and STOCKFISH_PATH configured. No external games are downloaded.
Difficulty is an initial estimate based on tactical depth and move uniqueness.
"""
import argparse
import hashlib
import os
import random

import chess
import chess.engine
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import engine
from app.puzzle_models import Puzzle
from ml.openings.course import COURSE
from ml.tactics.traits import move_traits, VALUES
from ml.puzzles.themes import puzzle_themes


def choose_move(board, rng):
    moves = list(board.legal_moves)
    weights = []
    for m in moves:
        piece = board.piece_type_at(m.from_square)
        weight = 1.0
        if board.is_capture(m):
            victim = board.piece_type_at(m.to_square) or chess.PAWN
            weight += 2 + VALUES[victim] / 2
        if board.gives_check(m): weight += 1.5
        if board.is_castling(m): weight += 5
        if piece in (chess.KNIGHT, chess.BISHOP) and chess.square_rank(m.from_square) == (0 if board.turn else 7):
            weight += 2
        if m.to_square in (chess.D4, chess.E4, chess.D5, chess.E5): weight += 1.5
        after = board.copy(stack=False)
        after.push(m)
        if after.is_attacked_by(not board.turn, m.to_square) and not after.is_attacked_by(board.turn, m.to_square):
            weight *= .25
        weights.append(weight)
    return rng.choices(moves, weights=weights, k=1)[0]


def candidates(seed):
    rng = random.Random(seed)
    while True:
        board = chess.Board()
        opening = rng.choice(COURSE).lines[0].split()
        for san in opening[:rng.randint(4, len(opening))]:
            board.push_san(san)
        for _ in range(rng.randint(10, 65)):
            if board.is_game_over(): break
            board.push(choose_move(board, rng))
            if board.ply() >= 12 and not board.is_game_over() and rng.random() < .17:
                yield board.copy(stack=True)


def make_puzzle(board, sf, rng, advanced=False, long=False):
    infos = sf.analyse(board, chess.engine.Limit(depth=18 if long else 14 if advanced else 13), multipv=3)
    if len(infos) < 2 or not infos[0].get("pv"): return None
    side = board.turn
    scores = [i["score"].pov(side).score(mate_score=10000) for i in infos]
    if scores[0] is None or scores[1] is None: return None
    gap = scores[0] - scores[1]
    if gap < (60 if advanced else 80) or scores[0] < -120 or scores[0] > 1800 and scores[0] < 9900: return None
    first = infos[0]["pv"][0]
    tags = move_traits(board, first, [m.uci() for m in infos[0]["pv"][1:3]])
    tactical = {"Fork", "Pin", "Skewer", "Discovered attack", "Sacrifice", "Check", "Capture", "Promotion"}
    if not advanced and not tactical.intersection(tags) and scores[0] < 9900: return None
    if advanced and board.is_capture(first) and board.gives_check(first) and scores[0] < 9900: return None
    # Most exercises have one to three decisions. Longer lines are reserved for forcing positions.
    decisions = rng.randint(6, 7) if long else rng.randint(2, 4) if advanced else rng.choices([1, 2, 3, 4, 5], weights=[30, 35, 22, 9, 4], k=1)[0]
    pv = infos[0]["pv"]
    solution, cursor = [], board.copy(stack=False)
    for move in pv[:2*decisions-1]:
        if move not in cursor.legal_moves: break
        solution.append(move.uci())
        cursor.push(move)
        if cursor.is_game_over(): break
    if not solution or advanced and len(solution) < 3 or long and len(solution) < 11: return None
    if advanced:
        cursor = board.copy(stack=False)
        for i, uci in enumerate(solution):
            m = chess.Move.from_uci(uci)
            if i % 2 == 0:
                tags.extend(t for t in move_traits(cursor, m, solution[i+1:i+3]) if t in tactical and t not in tags)
            cursor.push(m)
        if not tactical.intersection(tags) and scores[0] < 9900: return None
    if len(solution) % 2 == 0: solution.pop()
    if scores[0] >= 9900: tags = ["Checkmate"] + tags
    tags = [t for t in tags if t in tactical or t == "Checkmate"]
    complexity = len(solution)//2 + 1
    rating = max(600, min(2600, 650 + 220*(complexity-1) + rng.randrange(0, 501)
                            + (120 if "Sacrifice" in tags else 0) - min(200, gap//5)))
    if advanced:
        shallow = sf.analyse(board, chess.engine.Limit(depth=8)).get("pv", [])
        subtle = bool(shallow and shallow[0] != first)
        rating = min(2600, 1600 + 200*(complexity-2) + 250*subtle + rng.randrange(0, 260))
    if long:
        rating = min(2600, 2200 + 100*(complexity-6) + rng.randrange(0, 150))
    fen = board.fen()
    fingerprint = hashlib.sha256(" ".join(fen.split()[:4]).encode()).hexdigest()
    return Puzzle(fingerprint=fingerprint, fen=fen, last_uci=board.peek().uci() if board.move_stack else None,
                  solution=solution, themes=puzzle_themes(fen, solution, tags), rating=rating)


def generate(count=160, seed=42, max_candidates=5000, advanced=False, long=False):
    rng = random.Random(seed)
    added = 0
    with Session(engine()) as db, chess.engine.SimpleEngine.popen_uci(
            os.environ.get("STOCKFISH_PATH", "/usr/games/stockfish"), timeout=20) as sf:
        sf.configure({"Threads": 1, "Hash": 32})
        for n, board in enumerate(candidates(seed)):
            if n >= max_candidates or added >= count: break
            fingerprint = hashlib.sha256(" ".join(board.fen().split()[:4]).encode()).hexdigest()
            if db.scalar(select(Puzzle.id).where(Puzzle.fingerprint == fingerprint)): continue
            puzzle = make_puzzle(board, sf, rng, advanced or long, long)
            if puzzle:
                db.add(puzzle)
                db.commit()
                added += 1
                if added % 20 == 0: print(f"Generated {added} puzzles", flush=True)
    print(f"Added {added} puzzles", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--count", type=int, default=160)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--advanced", action="store_true")
    parser.add_argument("--long", action="store_true", help="Generate six- or seven-move advanced sequences")
    parser.add_argument("--max-candidates", type=int, default=5000)
    args = parser.parse_args()
    generate(args.count, args.seed, args.max_candidates, args.advanced, args.long)
