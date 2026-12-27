"""Bounded second-pass analysis for positions that need closer inspection."""
import chess
import chess.engine

MIN_REVIEW_DEPTH = 18

POLICIES = {
    "quick": {"base_seconds": None, "base_depth": 18, "extra_seconds": .6, "game_extra_seconds": 8, "max_depth": 20},
    "standard": {"base_seconds": None, "base_depth": 20, "extra_seconds": 1.8, "game_extra_seconds": 30, "max_depth": 25},
    "deep": {"base_seconds": None, "base_depth": 23, "extra_seconds": 5, "game_extra_seconds": 90, "max_depth": 32},
}


def baseline(settings):
    policy = POLICIES[settings.get("mode", "standard")]
    return {**settings, "seconds": None, "depth": max(MIN_REVIEW_DEPTH, settings.get("requested_depth") or policy["base_depth"])}


def reason(board, move, before, after, lines):
    if not lines or board.legal_moves.count() == 1:
        return None
    sign = 1 if board.turn else -1
    loss = (before["numeric"] - after["numeric"]) * sign
    probability_loss = (before["white_probability"] - after["white_probability"]) * sign
    if before.get("mate") != after.get("mate") and (before.get("mate") or after.get("mate")):
        return "mate change"
    if loss >= 90 or probability_loss >= .08:
        return "evaluation change"
    if board.is_capture(move):
        values = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3,
                  chess.ROOK: 5, chess.QUEEN: 9, chess.KING: 0}
        victim = board.piece_type_at(move.to_square) or chess.PAWN
        attacker = board.piece_type_at(move.from_square)
        cursor = board.copy(stack=False)
        cursor.push(move)
        recapture = any(cursor.is_capture(m) and m.to_square == move.to_square for m in cursor.legal_moves)
        if recapture and values.get(attacker, 0) > values.get(victim, 0):
            return "possible sacrifice"
    best = lines[0].get("uci", [])
    if board.gives_check(move) and best and best[0] != move.uci():
        return "forcing check"
    if best and best[0] == move.uci() and len(lines) > 1:
        second = lines[1].get("numeric")
        if second is not None and abs(before["numeric"] - second) >= 150:
            return "only strong move"
    if board.fullmove_number > 8 and best and best[0] != move.uci() and len(lines) > 1:
        second = lines[1].get("numeric")
        if second is not None and abs(before["numeric"] - second) <= 35:
            return "close alternatives"
    return None


def deep_target(board, move, before, after, lines):
    """Choose a verification depth from tactical and classification uncertainty."""
    why = reason(board, move, before, after, lines)
    if not lines or not lines[0].get("uci") or board.legal_moves.count() == 1:
        return None, None
    if why == "mate change":
        return 32, why
    if why == "possible sacrifice":
        return 30, why
    if why in ("evaluation change", "forcing check"):
        return 28, why
    if why == "only strong move":
        return 28, why
    if why == "close alternatives":
        return 26, why
    if lines[0].get("uci", [None])[0] != move.uci():
        sign = 1 if board.turn else -1
        loss = max(0, (before["white_probability"] - after["white_probability"]) * sign)
        if any(abs(loss - threshold) <= .015 for threshold in (.02, .05, .10, .20)):
            return 26, "classification boundary"
    if board.is_capture(move) or board.gives_check(move) or move.promotion:
        return 26, "tactical move"
    return None, None


def refine(engine, evaluate, board, move, before, after, lines, settings, run_id, remaining):
    if settings.get("mode") == "deep":
        depth, why = deep_target(board, move, before, after, lines)
        if not depth or depth <= (settings.get("requested_depth") or POLICIES["deep"]["base_depth"]):
            return None, 0
        # The baseline already reached depth 23. Bound extra work by position
        # so a difficult MultiPV search cannot monopolize all workers.
        cost = {"mate change": 12, "possible sacrifice": 10, "evaluation change": 8,
                "forcing check": 8, "only strong move": 8, "close alternatives": 5,
                "classification boundary": 6, "tactical move": 6}.get(why, 6)
        limits = {"seconds": cost / 2, "depth": depth, "multipv": settings["multipv"]}
    else:
        policy = POLICIES.get(settings.get("mode", "standard"), POLICIES["standard"])
        why = reason(board, move, before, after, lines)
        seconds = min(policy["extra_seconds"], remaining)
        if not why or seconds < .1:
            return None, 0
        limits = {"seconds": seconds / 2, "depth": policy["max_depth"], "multipv": settings["multipv"]}
        cost = seconds
    after_board = board.copy(stack=True)
    after_board.push(move)
    try:
        deep_before, deep_lines = evaluate(engine, board, limits, run_id)
        deep_after, next_lines = evaluate(engine, after_board, limits, run_id)
    except (TimeoutError, chess.engine.EngineError):
        return None, cost
    if not deep_before or not deep_after or not deep_lines:
        return None, cost
    old_depth = max((line.get("depth") or 0 for line in lines), default=0)
    new_depth = max((line.get("depth") or 0 for line in deep_lines), default=0)
    if new_depth <= old_depth:
        return None, cost
    after_depth = max((line.get("depth") or 0 for line in next_lines), default=new_depth)
    if after_depth < max(MIN_REVIEW_DEPTH, settings.get("requested_depth") or MIN_REVIEW_DEPTH, new_depth - 2):
        return None, cost
    deep_before = {**deep_before, "adaptive": {"reason": why, "depth": new_depth}}
    return (deep_before, deep_lines, deep_after, next_lines), cost
