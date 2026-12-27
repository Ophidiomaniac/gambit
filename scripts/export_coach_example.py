"""Print a synthetic review payload with the same builder used by inference.

Run from the repository root with the backend Python environment:
    python -m scripts.export_coach_example
The label and lines are illustrative, not a stored game or engine result.
"""
import json

import chess

from ml.coaching import coach_chain, prompts
from ml.coaching.evidence import capture_facts
from ml.coaching.move_facts import describe_move


def example():
    board = chess.Board("3q3k/8/8/4N3/8/8/8/4K3 w - - 0 1")
    move = board.parse_san("Nf7+")
    after = board.copy()
    after.push(move)
    line = []
    cursor = board.copy()
    for san in ("Nf7+", "Kg8", "Nxd8"):
        step = cursor.parse_san(san)
        line.append(step.uci())
        cursor.push(step)
    facts = {
        "fen": board.fen(), "after_fen": after.fen(), "colour": "white",
        "move": board.san(move), "label": "Great", "learner_colour": "white",
        "played_move_facts": describe_move(board, move), "best_move_facts": None,
        "lines": [{"uci": line, "capture_facts": capture_facts(board.fen(), line)}],
        "reply": {"uci": line[1:]},
        "reply_options": [{"uci": line[1:]}],
    }
    return {"task": "review", "evidence": coach_chain.sources_for(prompts.review_data(facts))}


if __name__ == "__main__":
    print(json.dumps(example(), indent=2, ensure_ascii=False))
