"""Maia continuations from each curated opening line's final position."""
from functools import lru_cache
import chess

from ml.human import maia
from ml.coaching.human_steps import continuation
from ml.openings.course import BY_ID


@lru_cache(maxsize=64)
def predictions(lesson_id, elo):
    lesson = BY_ID[lesson_id]
    result = []
    for line in lesson.lines:
        board = chess.Board()
        for san in line.split():
            board.push_san(san)
        fen = board.fen()
        choices = maia.predict(fen, elo, elo, count=3)["moves"]
        lines = []
        for choice in choices:
            moves = continuation(fen, choice["uci"], elo)
            cursor, san = board.copy(), []
            for uci in moves:
                move = chess.Move.from_uci(uci)
                san.append(cursor.san(move))
                cursor.push(move)
            lines.append({"uci": moves, "san": san})
        result.append({"opening": line, "fen": fen, "lines": lines})
    return {"elo": elo, "lines": result}
