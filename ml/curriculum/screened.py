"""Reusable explanations for screened scripted choices."""
from functools import lru_cache
import chess
from ml.curriculum.content import CONTENT
from ml.curriculum.study_slides import describe_move


@lru_cache(maxsize=1)
def index():
    return {(r["kind"], r["lesson"], r["fen"], r["played"]): r
            for r in CONTENT.get("screened_lines", [])}


def comparison(kind, lesson, board, move):
    record = index().get((kind, lesson, board.fen(), board.san(move)))
    if not record:
        return ""
    try:
        alternative = board.parse_san(record["alternative"])
    except ValueError:
        return ""
    return (" A stronger continuation starts with " + board.san(alternative) + ". " +
            describe_move(board, alternative))


def line_review(kind, lesson, frames):
    if not frames:
        return ""
    board = chess.Board(frames[0]["fen"])
    notes = []
    for frame in frames[1:]:
        move = chess.Move.from_uci(frame["uci"])
        if move not in board.legal_moves:
            break
        note = comparison(kind, lesson, board, move)
        if note:
            notes.append("For " + board.san(move) + ", compare the alternative." + note)
        board.push(move)
    return " ".join(notes[:2])
