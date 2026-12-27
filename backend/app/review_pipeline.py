"""Bounded, ordered game analysis with independent Stockfish workers."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from queue import Queue
from types import SimpleNamespace
import os

import chess
import chess.engine

from app.classification import classify
from app.models import AnalyzedMove
from ml.coaching import adaptive
from ml.endgames import syzygy


def worker_count(name, default, maximum):
    return max(1, min(maximum, int(os.environ.get(name, str(default)))))


def analyse_game(board, moves, settings, run_id, evaluate, on_move):
    """Evaluate adjacent positions once, retaining the full move stack for draws."""
    positions = [board.copy(stack=True)]
    descriptions = []
    for move in moves:
        if move not in board.legal_moves:
            raise ValueError("Illegal game continuation")
        descriptions.append(SimpleNamespace(uci=move.uci(), san=board.san(move),
            colour="white" if board.turn else "black", move_number=board.fullmove_number,
            fen_before=board.fen(), lines=[]))
        board = board.copy(stack=True)
        board.push(move)
        positions.append(board)
    baseline = adaptive.baseline(settings)
    policy = adaptive.POLICIES[settings["mode"]]
    remaining = policy["game_extra_seconds"]
    refinements = 0
    count = worker_count("GAMBIT_STOCKFISH_WORKERS", 4, 8)
    with ExitStack() as stack:
        available = Queue()
        for i in range(count):
            engine = stack.enter_context(chess.engine.SimpleEngine.popen_uci(
                os.environ.get("STOCKFISH_PATH", "/usr/games/stockfish"), timeout=15))
            engine.configure(syzygy.engine_options(engine, {"Threads": 1, "Hash": 64}, positions[0]))
            available.put(engine)
        engine_name = engine.id.get("name", "Stockfish")[:128]
        def with_engine(function, *args):
            engine = available.get()
            try:
                return function(engine, *args)
            finally:
                available.put(engine)
        with ThreadPoolExecutor(max_workers=count, thread_name_prefix="stockfish-review") as pool:
            # Keep a bounded look-ahead so verification searches are not stuck behind the whole game.
            pending = {}
            next_position = 0
            def fill(until):
                nonlocal next_position
                while next_position < len(positions) and next_position <= until:
                    pending[next_position] = pool.submit(with_engine, evaluate, positions[next_position], baseline, run_id)
                    next_position += 1
            fill(count)
            rows = []
            for i, move in enumerate(moves):
                before, lines = pending.pop(i).result()
                after, next_lines = pending[i + 1].result()
                if before is None or after is None:
                    raise ValueError("Engine returned no evaluation")
                fill(i + count + 1)
                # Allocate the game-wide verification budget in game order.
                if adaptive.reason(positions[i], move, before, after, lines) and remaining >= .1:
                    refined, cost = pool.submit(with_engine, adaptive.refine, evaluate, positions[i], move,
                        before, after, lines, settings, run_id, remaining).result()
                    remaining -= cost
                    if refined:
                        before, lines, after, next_lines = refined
                        refinements += 1
                desc = descriptions[i]
                label, loss, forced = classify(positions[i], move, before, after, lines)
                row = AnalyzedMove(analysis_id=run_id, ply=i + 1, fen_before=desc.fen_before,
                    fen_after=positions[i + 1].fen(), san=desc.san, uci=desc.uci, colour=desc.colour,
                    move_number=desc.move_number, before_score=before, after_score=after,
                    lines=lines, after_lines=next_lines, label=label, cp_loss=loss, forced=forced)
                rows.append(row)
                on_move(row, descriptions[i + 1] if i + 1 < len(moves) else None)
            return rows, {"refined_positions": refinements,
                          "extra_budget_used": round(policy["game_extra_seconds"] - remaining, 2),
                          "stockfish_workers": count, "engine": engine_name}
