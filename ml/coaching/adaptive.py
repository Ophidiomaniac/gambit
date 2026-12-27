"""Bounded second-pass analysis for positions that need closer inspection."""
import chess
import chess.engine

POLICIES = {
    "quick": {"base_seconds": .12, "base_depth": 14, "extra_seconds": .6, "game_extra_seconds": 8, "max_depth": 20},
    "standard": {"base_seconds": .35, "base_depth": 17, "extra_seconds": 1.8, "game_extra_seconds": 30, "max_depth": 25},
    "deep": {"base_seconds": 1.2, "base_depth": None, "extra_seconds": 5, "game_extra_seconds": 90, "max_depth": 32},
}


def baseline(settings):
    policy = POLICIES[settings.get("mode", "standard")]
    return {**settings, "seconds": policy["base_seconds"], "depth": policy["base_depth"]}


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


def refine(engine, evaluate, board, move, before, after, lines, settings, run_id, remaining):
    policy = POLICIES.get(settings.get("mode", "standard"), POLICIES["standard"])
    why = reason(board, move, before, after, lines)
    seconds = min(policy["extra_seconds"], remaining)
    if not why or seconds < .1:
        return None, 0
    depth = policy["max_depth"]
    limits = {"seconds": seconds / 2, "depth": depth, "multipv": settings["multipv"]}
    after_board = board.copy(stack=True)
    after_board.push(move)
    try:
        deep_before, deep_lines = evaluate(engine, board, limits, run_id)
        deep_after, next_lines = evaluate(engine, after_board, limits, run_id)
    except (TimeoutError, chess.engine.EngineError):
        return None, seconds
    if not deep_before or not deep_after or not deep_lines:
        return None, seconds
    old_depth = max((line.get("depth") or 0 for line in lines), default=0)
    new_depth = max((line.get("depth") or 0 for line in deep_lines), default=0)
    if new_depth <= old_depth:
        return None, seconds
    after_depth = max((line.get("depth") or 0 for line in next_lines), default=new_depth)
    if after_depth < new_depth - 2:
        return None, seconds
    deep_before = {**deep_before, "adaptive": {"reason": why, "depth": new_depth}}
    return (deep_before, deep_lines, deep_after, next_lines), seconds
