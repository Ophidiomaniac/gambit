"""Per-game statistics retained after detailed review data is removed."""
from collections import Counter
import io

import chess
import chess.pgn

from ml.coaching.learner import ERRORS
from app.classification import move_accuracy
from ml.coaching.tactics import phase
from ml.tactics.traits import stored_traits


def summarize(moves, colour):
    labels = {"white": Counter(), "black": Counter()}
    phases, traits = {}, Counter()
    for move in moves:
        labels[move.colour][move.label] += 1
        if move.colour != colour:
            continue
        reply = (move.after_lines or [{}])[0].get("uci", [])
        traits.update(stored_traits(move.fen_before, move.uci, " ".join(reply[:5])))
        if move.label.lower() in ERRORS and move.lines and move.lines[0].get("uci"):
            try:
                position = chess.Board(move.fen_before)
                best = chess.Move.from_uci(move.lines[0]["uci"][0])
                if best in position.legal_moves:
                    tactical = set(stored_traits(move.fen_before, best.uci(), " ".join(move.lines[0]["uci"][1:5])))
                    if tactical.intersection({"Fork", "Pin", "Skewer", "Discovered attack", "Sacrifice"}):
                        traits["Missed tactic"] += 1
            except (ValueError, IndexError):
                pass
        if move.label.lower() in {"blunder", "mistake", "miss"}:
            traits["Material or positional error"] += 1
        bucket = phases.setdefault(phase(chess.Board(move.fen_before)), {"moves": 0, "errors": 0, "accuracy_sum": 0.0})
        bucket["moves"] += 1
        best = bool(move.lines and move.lines[0].get("uci") and move.lines[0]["uci"][0] == move.uci)
        accuracy = move_accuracy(move.before_score, move.after_score, move.colour == "white", move.forced, best)
        bucket["accuracy_sum"] += accuracy if accuracy is not None else (
            0 if not move.forced and move.label.lower() in ERRORS else 100)
        bucket["errors"] += int(not move.forced and move.label.lower() in ERRORS)
    return {"labels": {side: dict(values) for side, values in labels.items()},
            "phases": phases, "traits": dict(traits)}


def basic_traits(pgn, colour):
    """Recover board-only themes for older archives; engine lines are unavailable."""
    tags = Counter()
    try:
        game = chess.pgn.read_game(io.StringIO(pgn or ""))
        if not game or game.errors:
            return {}
        board = game.board()
        for move in game.mainline_moves():
            if ("white" if board.turn else "black") == colour:
                tags.update(stored_traits(board.fen(), move.uci()))
            board.push(move)
    except (ValueError, TypeError):
        return {}
    return dict(tags)
