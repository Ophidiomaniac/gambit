"""Bounded, ordered game analysis with independent Stockfish workers."""
from concurrent.futures import ThreadPoolExecutor, as_completed, wait, FIRST_COMPLETED
from contextlib import ExitStack
import threading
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


def analyse_game(board, moves, settings, run_id, evaluate, on_move, on_scan=lambda count: None, cancellation=None, on_depth=None):
    """Evaluate adjacent positions once, retaining the full move stack for draws."""
    check = cancellation.check if cancellation else lambda: None
    check()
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
    if on_depth:
        baseline["_on_depth"] = on_depth
    policy = adaptive.POLICIES[settings["mode"]]
    remaining = policy["game_extra_seconds"]
    refinements = 0
    count = worker_count("GAMBIT_STOCKFISH_WORKERS", 4, 8)
    with ExitStack() as stack:
        available = []
        condition = threading.Condition()
        waiting_baselines = waiting_verifications = active_verifications = 0
        for i in range(count):
            engine = stack.enter_context(chess.engine.SimpleEngine.popen_uci(
                os.environ.get("STOCKFISH_PATH", "/usr/games/stockfish"), timeout=15))
            engine.configure(syzygy.engine_options(engine, {"Threads": 1, "Hash": 64}, positions[0]))
            if cancellation:
                cancellation.register(engine)
                stack.callback(cancellation.unregister, engine)
            available.append(engine)
        engine_name = engine.id.get("name", "Stockfish")[:128]
        def with_engine(function, *args, verification=False):
            nonlocal waiting_baselines, waiting_verifications, active_verifications
            with condition:
                if verification:
                    waiting_verifications += 1
                else:
                    waiting_baselines += 1
                try:
                    while (not available
                           or (verification and waiting_baselines and active_verifications >= 1)
                           or (not verification and waiting_verifications and not active_verifications
                               and len(available) == 1)):
                        condition.wait()
                    engine = available.pop()
                    if verification:
                        active_verifications += 1
                finally:
                    if verification:
                        waiting_verifications -= 1
                    else:
                        waiting_baselines -= 1
                    condition.notify_all()
            try:
                check()
                return function(engine, *args)
            finally:
                with condition:
                    available.append(engine)
                    if verification:
                        active_verifications -= 1
                    condition.notify_all()
        with ThreadPoolExecutor(max_workers=count, thread_name_prefix="stockfish-review") as pool, \
             ThreadPoolExecutor(max_workers=count, thread_name_prefix="stockfish-verify") as verifiers:
            # Baselines and verification complete independently. A slow position
            # must not prevent later, already available positions from progressing.
            baselines, verification, results, rows = {}, {}, {}, {}
            next_position = next_in_order = 0
            scanned_positions = set()
            scan_lock = threading.Lock()
            scanned_plies = 0
            def position_done(index, future):
                nonlocal scanned_plies
                if future.cancelled() or future.exception() is not None:
                    return
                with scan_lock:
                    scanned_positions.add(index)
                    # Each position after a move represents one searched ply.
                    # Adjacent positions are needed for classification, but
                    # waiting for pairs hides completed Stockfish searches.
                    scanned_plies += int(index > 0)
                    count_done = scanned_plies
                on_scan(count_done)
            def fill():
                nonlocal next_position
                while next_position < len(positions) and len(baselines) < count * 2:
                    index = next_position
                    future = pool.submit(with_engine, evaluate, positions[index], baseline, run_id)
                    baselines[future] = index
                    future.add_done_callback(lambda f, index=index: position_done(index, f))
                    next_position += 1
            def finish_move(i, before, lines, after, next_lines, budget):
                move, desc = moves[i], descriptions[i]
                refined = False
                if budget is not None:
                    result, _ = with_engine(adaptive.refine, evaluate, positions[i], move, before, after,
                                            lines, settings, run_id, budget, verification=True)
                    if result:
                        before, lines, after, next_lines = result
                        refined = True
                label, loss, forced = classify(positions[i], move, before, after, lines)
                row = AnalyzedMove(analysis_id=run_id, ply=i + 1, fen_before=desc.fen_before,
                    fen_after=positions[i + 1].fen(), san=desc.san, uci=desc.uci, colour=desc.colour,
                    move_number=desc.move_number, before_score=before, after_score=after,
                    lines=lines, after_lines=next_lines, label=label, cp_loss=loss, forced=forced)
                return row, refined
            def accept(result):
                nonlocal refinements
                row, refined = result
                refinements += int(refined)
                rows[row.ply] = row
                on_move(row, descriptions[row.ply] if row.ply < len(moves) else None)
            def schedule(i):
                nonlocal remaining
                before, lines = results[i]
                after, next_lines = results[i + 1]
                if before is None or after is None:
                    raise ValueError("Engine returned no evaluation")
                move = moves[i]
                needs_refinement = (adaptive.deep_target(positions[i], move, before, after, lines)[0]
                    if settings["mode"] == "deep" else adaptive.reason(positions[i], move, before, after, lines))
                budget = None
                if needs_refinement and (settings["mode"] == "deep" or remaining >= .1):
                    budget = min(policy["extra_seconds"], remaining) if settings["mode"] != "deep" else remaining
                    if settings["mode"] != "deep":
                        remaining -= budget
                if budget is None:
                    accept(finish_move(i, before, lines, after, next_lines, None))
                else:
                    future = verifiers.submit(finish_move, i, before, lines, after, next_lines, budget)
                    verification[future] = i
            scheduled = set()
            fill()
            while baselines or verification:
                check()
                done, _ = wait(list(baselines) + list(verification), timeout=.2, return_when=FIRST_COMPLETED)
                candidates = set()
                for future in done:
                    if future in verification:
                        del verification[future]
                        accept(future.result())
                    else:
                        index = baselines.pop(future)
                        results[index] = future.result()
                        candidates.update((index - 1, index))
                fill()
                if settings["mode"] == "deep":
                    for i in sorted(candidates):
                        if 0 <= i < len(moves) and i not in scheduled and i in results and i + 1 in results:
                            scheduled.add(i)
                            schedule(i)
                else:
                    # Preserve the game-wide time budget allocation in move order.
                    while next_in_order < len(moves) and next_in_order in results and next_in_order + 1 in results:
                        schedule(next_in_order)
                        next_in_order += 1
            check()
            if len(rows) != len(moves):
                raise ValueError("Incomplete game analysis")
            return [rows[p] for p in sorted(rows)], {"refined_positions": refinements,
                          "extra_budget_used": round(policy["game_extra_seconds"] - remaining, 2),
                          "stockfish_workers": count, "engine": engine_name}
