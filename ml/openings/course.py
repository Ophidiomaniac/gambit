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


COURSE = (
    Lesson("scotch", "Scotch Game", "white", "Open the centre early with d4 and develop actively.",
           ("e4 e5 Nf3 Nc6 d4 exd4 Nxd4 Nf6 Nxc6 bxc6",)),
    Lesson("vienna", "Vienna Game", "white", "Develop the knight to c3 and prepare f4 when the centre allows it.",
           ("e4 e5 Nc3 Nf6 f4 d5 fxe5 Nxe4 Nf3",)),
    Lesson("slav", "Slav Defence", "black", "Support d5 with c6 while keeping the light bishop flexible.",
           ("d4 d5 c4 c6 Nf3 Nf6 Nc3 dxc4 a4 Bf5",)),
    Lesson("scandinavian", "Scandinavian Defence", "black", "Challenge e4 immediately and develop while protecting the queen.",
           ("e4 d5 exd5 Qxd5 Nc3 Qa5 d4 Nf6 Nf3 c6",)),
    Lesson("italian", "Italian Game", "white", "Develop the bishop toward f7 and castle before starting an attack.",
           ("e4 e5 Nf3 Nc6 Bc4 Bc5 c3 Nf6 d3 d6 O-O O-O",)),
    Lesson("ruy", "Ruy Lopez", "white", "Pin pressure on the e5 pawn and prepare the centre with c3 and d4.",
           ("e4 e5 Nf3 Nc6 Bb5 a6 Ba4 Nf6 O-O Be7",)),
    Lesson("sicilian", "Sicilian Defence", "black", "Challenge d4 from the flank and develop toward queenside counterplay.",
           ("e4 c5 Nf3 d6 d4 cxd4 Nxd4 Nf6 Nc3 a6",)),
    Lesson("french", "French Defence", "black", "Build a resilient pawn centre and challenge White's e5 pawn with c5.",
           ("e4 e6 d4 d5 e5 c5 c3 Nc6 Nf3 Qb6",)),
    Lesson("caro", "Caro-Kann Defence", "black", "Support d5 with c6 and develop the light-squared bishop before playing e6.",
           ("e4 c6 d4 d5 Nc3 dxe4 Nxe4 Bf5 Ng3 Bg6",)),
    Lesson("queens", "Queen's Gambit", "white", "Offer the c-pawn to gain central influence and develop smoothly.",
           ("d4 d5 c4 e6 Nc3 Nf6 Bg5 Be7 e3 O-O",)),
    Lesson("london", "London System", "white", "Develop the bishop outside the pawn chain and build a stable centre.",
           ("d4 d5 Nf3 Nf6 Bf4 e6 e3 Be7 c3 O-O",
            "d4 Nf6 Nf3 d5 Bf4 e6 e3 Be7 c3 O-O")),
    Lesson("kings", "King's Indian Defence", "black", "Fianchetto the bishop and prepare a central or kingside counterattack.",
           ("d4 Nf6 c4 g6 Nc3 Bg7 e4 d6 Nf3 O-O",)),
)
from ml.openings.extra import COURSES as EXTRA_COURSES
COURSE += tuple(Lesson(i, title, side, idea, (line,)) for i, title, side, idea, line in EXTRA_COURSES)
COURSE += (Lesson("reti", "Réti / Zukertort Opening", "white",
    "Develop the king's knight to f3, control e5 and d4, and choose a central plan after Black responds.",
    ("Nf3 d5 c4 e6 g3 Nf6 Bg2 Be7 O-O O-O d4",
     "Nf3 Nf6 g3 d5 Bg2 c5 O-O Nc6 d4",
     "Nf3 c5 c4 Nc6 Nc3 g6 g3 Bg7 Bg2",
     "Nf3 d5 b3 Nf6 Bb2 e6 e3")),)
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
