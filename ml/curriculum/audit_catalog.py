"""Validate the shared catalogue without writing to the application database."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import threading

import chess
import chess.engine

from ml.curriculum.content import CONTENT
from ml.curriculum.verify import lines
from ml.endgames.course import COURSES
from ml.learning.catalog import BY_ID as CONCEPTS
from ml.openings.course import BY_ID as OPENINGS
from ml.patterns.catalog import PATTERNS
from ml.patterns.engine import board_for


def collect():
    """Validate positions and collect unique scripted moves with their origins."""
    moves = {}
    counts = {}
    for kind, catalog in (("opening", OPENINGS), ("concept", CONCEPTS)):
        for ident in catalog:
            count = 0
            for fen, sequence in lines(kind, ident):
                board = chess.Board(fen)
                if not board.is_valid():
                    raise ValueError(f"{kind}/{ident}: invalid starting position")
                for san in sequence:
                    move = board.parse_san(san)
                    moves.setdefault((board.fen(), move.uci()), set()).add(f"{kind}/{ident}")
                    board.push(move)
                    count += 1
            counts[f"{kind}/{ident}"] = count
    for course in COURSES:
        for fen in course[3]:
            if not chess.Board(fen).is_valid():
                raise ValueError(f"endgame/{course[0]}: invalid position")
        counts[f"endgame/{course[0]}"] = len(course[3])
    for pattern in PATTERNS:
        for side in (chess.WHITE, chess.BLACK):
            if not board_for(pattern, side).is_valid():
                raise ValueError(f"pattern/{pattern.id}: invalid position")
        counts[f"pattern/{pattern.id}"] = 2
    for ident, stages in CONTENT["patterns"]["pinned_curricula"].items():
        for stage in stages:
            for step in stage["steps"]:
                if not chess.Board(step["fen"]).is_valid():
                    raise ValueError(f"pattern/{ident}: invalid teaching position")
    return moves, counts


def engine_audit(moves, depth, workers):
    local = threading.local()
    engines = []
    lock = threading.Lock()
    limit = chess.engine.Limit(depth=depth)

    def check(item):
        (fen, uci), origins = item
        if not hasattr(local, "engine"):
            local.engine = chess.engine.SimpleEngine.popen_uci(
                os.environ.get("STOCKFISH_PATH", "/usr/games/stockfish"))
            local.engine.configure({"Threads": 1, "Hash": 32})
            with lock:
                engines.append(local.engine)
        board = chess.Board(fen)
        move = chess.Move.from_uci(uci)
        best = local.engine.analyse(board, limit)
        if best["pv"][0] == move:
            return None
        played = local.engine.analyse(board, limit, root_moves=[move])
        a = best["score"].pov(board.turn).score(mate_score=10000)
        b = played["score"].pov(board.turn).score(mate_score=10000)
        if a - b < 100:
            return None
        return {"lessons": sorted(origins), "fen": fen, "played": board.san(move),
                "alternative": board.san(best["pv"][0]), "estimated_loss_cp": a - b}

    try:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            return [result for result in pool.map(check, moves.items()) if result]
    finally:
        for engine in engines:
            engine.quit()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--depth", type=int, default=0, help="Stockfish depth, 0 for validation only")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    if args.depth < 0 or args.workers < 1:
        parser.error("Depth must be nonnegative and workers positive")
    moves, counts = collect()
    report = {"lessons": len(counts), "scripted_moves": sum(counts.values()),
              "unique_positions_and_moves": len(moves), "counts": counts}
    if args.depth:
        report["depth"] = args.depth
        report["warnings"] = engine_audit(moves, args.depth, args.workers)
    if args.report:
        args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"Validated {len(counts)} lessons and {len(moves)} unique scripted moves.")
    if args.depth:
        print(f"Engine warnings at depth {args.depth}: {len(report['warnings'])}")


if __name__ == "__main__":
    main()
