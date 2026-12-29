"""Curated opening lessons. Lines are connected by chess position to support transpositions."""
from dataclasses import dataclass
import chess


@dataclass(frozen=True)
class Lesson:
    id: str
    title: str
    colour: str
    idea: str
    lines: tuple[str, ...]


from ml.curriculum.content import CONTENT

COURSE = tuple(Lesson(c["id"], c["title"], c["colour"], c["idea"], tuple(c["lines"]))
               for c in CONTENT["openings"]["courses"])
BY_ID = {lesson.id: lesson for lesson in COURSE}


def key(board):
    # Move counters do not affect opening identity.
    return " ".join(board.fen().split()[:4])


def graph(lesson):
    edges = {}
    ends = set()
    for line in lesson.lines:
        board = chess.Board()
        for san in line.split():
            move = board.parse_san(san)
            edges.setdefault(key(board), [])
            if move.uci() not in edges[key(board)]:
                edges[key(board)].append(move.uci())
            board.push(move)
        ends.add(key(board))
    return edges, ends


def advance(lesson, path, choice=None):
    edges, ends = graph(lesson)
    board = chess.Board()
    side = lesson.colour == "white"
    history = []
    for uci in path:
        if uci not in edges.get(key(board), []):
            raise ValueError("Invalid lesson path")
        history.append({"uci": uci, "san": board.san(chess.Move.from_uci(uci))})
        board.push_uci(uci)
    feedback = None
    if choice is not None:
        if key(board) in ends or board.turn != side:
            raise ValueError("No move is expected here")
        if choice not in edges.get(key(board), []):
            feedback = "That move leaves the lesson line. Try again."
        else:
            history.append({"uci": choice, "san": board.san(chess.Move.from_uci(choice))})
            board.push_uci(choice)
            feedback = "Correct."
    while key(board) not in ends and board.turn != side:
        options = edges.get(key(board), [])
        if not options:
            break
        uci = options[0]
        history.append({"uci": uci, "san": board.san(chess.Move.from_uci(uci))})
        board.push_uci(uci)
    options = [] if key(board) in ends else edges.get(key(board), [])
    return {"fen": board.fen(), "path": [h["uci"] for h in history], "history": history,
            "complete": key(board) in ends, "feedback": feedback,
            "hint": board.san(chess.Move.from_uci(options[0])) if options else None}
