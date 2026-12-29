"""Audit saved study moves with independent Stockfish workers.

Print a JSON report to stdout. Use --workers to control CPU usage.
This is a depth-limited screening pass, not proof of a position's value.
"""
import argparse
import json
import os
from concurrent.futures import ThreadPoolExecutor
import chess
import chess.engine
from ml.curriculum.content import CONTENT


def audit_chunk(items, depth):
    results = []
    path = os.environ.get("STOCKFISH_PATH", "/usr/games/stockfish")
    with chess.engine.SimpleEngine.popen_uci(path, timeout=30) as engine:
        engine.configure({"Threads": 1, "Hash": 32})
        limit = chess.engine.Limit(depth=depth)
        for kind, ident, index, case in items:
            board = chess.Board(case["fen"])
            for ply, uci in enumerate(case["moves"]):
                move = chess.Move.from_uci(uci)
                if move not in board.legal_moves:
                    results.append({"kind": kind, "lesson": ident, "case": index, "ply": ply, "invalid": uci})
                    break
                best = engine.analyse(board, limit)
                best_move = best["pv"][0]
                if best_move != move:
                    played = engine.analyse(board, limit, root_moves=[move])
                    side = board.turn
                    a = best["score"].pov(side).score(mate_score=10000)
                    b = played["score"].pov(side).score(mate_score=10000)
                    loss = max(0, a-b)
                    if loss >= 100:
                        results.append({"kind": kind, "lesson": ident, "case": index, "ply": ply,
                                        "played": board.san(move), "alternative": board.san(best_move),
                                        "alternative_uci": best_move.uci(), "loss": loss})
                board.push(move)
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--depth", type=int, default=12)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    items = [(kind, ident, i, case) for kind, lessons in CONTENT["study_examples"].items()
             for ident, cases in lessons.items() for i, case in enumerate(cases)]
    workers = max(1, min(args.workers, 8))
    chunks = [items[i::workers] for i in range(workers)]
    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = [entry for chunk in pool.map(lambda c: audit_chunk(c, args.depth), chunks) for entry in chunk]
    print(json.dumps({"depth": args.depth, "cases": len(items),
                      "moves": sum(len(c["moves"]) for _, _, _, c in items),
                      "flags": results}, ensure_ascii=False))


if __name__ == "__main__":
    main()
