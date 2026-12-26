"""One primary teaching theme per general puzzle."""
import chess

from ml.tactics.traits import move_traits

MATES = ("Mate in 1", "Mate in 2", "Mate in 3", "Mate in 4+")
TACTICS = ("Fork", "Pin", "Skewer", "Discovered attack", "Deflection",
           "Remove the defender", "Interference", "Sacrifice", "Trapped piece",
           "Promotion", "Passed pawn", "Hanging piece", "Exchange", "Material gain",
           "King attack", "Defensive move", "Positional improvement")
THEMES = MATES + TACTICS

_ALIASES = {
    "fork": "Fork", "pin": "Pin", "skewer": "Skewer",
    "discovered attack": "Discovered attack", "discovered check": "Discovered attack",
    "deflection": "Deflection", "attraction": "Deflection",
    "capturing the defender": "Remove the defender", "remove defender": "Remove the defender",
    "interference": "Interference", "sacrifice": "Sacrifice",
    "trapped piece": "Trapped piece", "underpromotion": "Promotion", "promotion": "Promotion",
    "passed pawn": "Passed pawn", "hanging piece": "Hanging piece",
    "trade": "Exchange", "exchange": "Exchange", "kingside attack": "King attack",
    "queenside attack": "King attack", "attacking f2 or f7": "King attack",
    "defensive move": "Defensive move", "material gain": "Material gain",
}


def primary_theme(fen, solution, tags=()):
    """Prefer a specific mate length, then a concrete tactical motif."""
    raw = {str(t).strip().lower().replace("_", " ") for t in tags or ()}
    if len(raw) == 1:
        canonical = next((t for t in THEMES if t.lower() in raw), None)
        if canonical: return canonical
    for n, word in ((1, "one"), (2, "two"), (3, "three"), (4, "four"), (5, "five")):
        if raw & {f"mate in {n}", f"mate in {word}", f"matein{n}"}:
            return f"Mate in {n}" if n < 4 else "Mate in 4+"
    if "mate in 4+" in raw or "mate in five or more" in raw:
        return "Mate in 4+"
    direct_exchange = False
    try:
        board = chess.Board(fen)
        first = chess.Move.from_uci(solution[0])
        if first in board.legal_moves:
            # Check the actual line for mate even when source tags are incomplete.
            cursor = board.copy(stack=False)
            for ply, uci in enumerate(solution):
                move = chess.Move.from_uci(uci)
                if move not in cursor.legal_moves: break
                cursor.push(move)
                if cursor.is_checkmate() and ply % 2 == 0:
                    n = ply // 2 + 1
                    return f"Mate in {n}" if n < 4 else "Mate in 4+"
            derived = set(move_traits(board, first, solution[1:4]))
            if board.is_capture(first) and len(solution) > 1:
                victim = board.piece_type_at(first.to_square)
                attacker = board.piece_type_at(first.from_square)
                after = board.copy(stack=False)
                after.push(first)
                reply = chess.Move.from_uci(solution[1])
                values = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9}
                if (reply in after.legal_moves and after.is_capture(reply) and reply.to_square == first.to_square
                        and victim and abs(values.get(victim, 0) - values.get(attacker, 0)) <= 1):
                    derived.add("Exchange")
                    direct_exchange = True
        else:
            derived = set()
    except (ValueError, IndexError, TypeError):
        derived = set()
    candidates = {_ALIASES[t] for t in raw if t in _ALIASES}
    candidates.update(t for t in TACTICS if t.lower() in raw)
    if direct_exchange and not candidates:
        return "Exchange"
    candidates.update(t for t in derived if t in TACTICS)
    return next((theme for theme in TACTICS if theme in candidates), "Positional improvement")


def puzzle_themes(fen, solution, initial=()):
    # Keep the JSON shape used by existing imports and readers, with one value.
    return [primary_theme(fen, solution, initial)]
