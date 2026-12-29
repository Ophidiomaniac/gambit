"""Study chapters assembled from reviewed notes and legal, replayable examples."""
from functools import lru_cache
import os
import chess
import chess.engine
from ml.endgames import engine as endgame_engine

from ml.curriculum.notes import OPENINGS, ENDGAMES, MIDDLEGAMES, CONCEPT_NOTES
from ml.learning.catalog import BY_ID as CONCEPTS, GAMBIT_THEORY
from ml.openings.course import BY_ID as OPENINGS_BY_ID
from ml.openings.details import DETAILS
from ml.endgames.course import BY_ID as ENDGAMES_BY_ID, TECHNIQUES
from ml.coaching.service import CoachError

REVISION = "2026-12-29-slides-1"


@lru_cache(maxsize=128)
def endgame_replay(fen):
    """Calculate a short example only when requested. Never accept a client FEN."""
    board = chess.Board(fen)
    positions = [{"fen": board.fen(), "san": None, "uci": None}]
    try:
        with endgame_engine.session() as engine:
            pv = engine.analyse(board, chess.engine.Limit(depth=12))["pv"][:6]
        for move in pv:
            if move not in board.legal_moves:
                break
            san = board.san(move)
            board.push(move)
            positions.append({"fen": board.fen(), "san": san, "uci": move.uci()})
    except (OSError, TimeoutError, chess.engine.EngineError, KeyError):
        pass
    return positions


def replay(setup, line=""):
    board = chess.Board(setup[4:]) if setup.startswith("fen:") else chess.Board()
    if not setup.startswith("fen:"):
        for san in setup.split():
            board.push_san(san)
    if not board.is_valid():
        raise ValueError("Invalid study position")
    positions = [{"fen": board.fen(), "san": None, "uci": None}]
    for san in line.split():
        move = board.parse_san(san)
        actual = board.san(move)
        board.push(move)
        positions.append({"fen": board.fen(), "san": actual, "uci": move.uci()})
    return positions


def split_line(line, start=4):
    moves = line.split()
    return replay(" ".join(moves[:start]), " ".join(moves[start:]))


def chapter(title, paragraphs, positions=None, question=None, answer=None):
    return {"title": title, "paragraphs": [p for p in paragraphs if p],
            "positions": positions or [], "question": question, "answer": answer}


@lru_cache(maxsize=256)
def chapters(kind, lesson_id):
    from ml.curriculum.study_slides import chapters_for
    authored = chapters_for(kind, lesson_id)
    if authored is not None:
        return authored
    if kind == "opening" and lesson_id in OPENINGS_BY_ID:
        lesson = OPENINGS_BY_ID[lesson_id]
        structure, plan, comparison, variants, challenges = DETAILS[lesson_id]
        recognition, preparation, defense, transition = OPENINGS[lesson_id]
        main = split_line(lesson.lines[0])
        alternative = split_line(variants[0])
        challenge = split_line(challenges[0])
        return [
            chapter("1 · Recognise the position", [structure, recognition], main,
                    "Which features of the centre determine your plan?", recognition),
            chapter("2 · Build a plan", [plan, preparation], main,
                    "What must be ready before you commit to the main plan?", preparation),
            chapter("3 · Compare alternatives", [comparison, defense], alternative,
                    "How does the opponent change the plan?", defense),
            chapter("4 · Test the response", [defense, "Replay the position and predict the next move before advancing."], challenge,
                    "Which opponent threat would make you change your plan?", defense),
            chapter("5 · Enter the middlegame", [transition, "Identify the least active piece and the most useful pawn break before moving on."], main,
                    "What should you assess when the memorised moves end?", transition),
        ]
    if kind == "endgame" and lesson_id in ENDGAMES_BY_ID:
        course = ENDGAMES_BY_ID[lesson_id]
        recognition, plan, caution = ENDGAMES[lesson_id]
        first = replay("fen:" + course[3][0])
        second = replay("fen:" + course[3][1])
        third = replay("fen:" + course[3][2])
        return [
            chapter("1 · Recognise the ending", [course[2], recognition], first,
                    "What determines the result in this type of ending?", recognition),
            chapter("2 · Build the technique", [plan, "Before each move, count the defender's legal replies and identify the square you want to control."], first,
                    "What is the next step in the technique?", plan),
            chapter("3 · Check the defence", [caution, "Try reversing the side to move mentally. Look for checks, captures and stalemate resources."], second,
                    "Which defensive resource should you check first?", caution),
            chapter("4 · Apply the technique", [plan, "Compare the new position with the first one. Identify what changes your move order."], third,
                    "What changes the move order here?", caution),
            chapter("5 · Transfer to a new position", [recognition, "Set up a fresh position and name the key squares, the defender's resources and the result you expect after the next exchange."], first,
                    "What should you check before committing to the technique?", caution),
        ]
    if kind == "concept" and lesson_id == "minor-piece-decisions":
        from ml.curriculum.content import CONTENT
        return [
            chapter(f"{i} · {item['title']}", item["paragraphs"],
                    replay(item["example"]["setup"], item["example"]["line"]),
                    item["question"], item["answer"])
            for i, item in enumerate(CONTENT["study_notes"]["minor_piece_decisions"], 1)
        ]
    if kind == "concept" and lesson_id in CONCEPTS:
        lesson = CONCEPTS[lesson_id]
        from ml.learning.courses import compiled
        examples = []
        for example in lesson.examples:
            fen, _, moves = compiled(example)
            board = chess.Board(fen)
            positions = [{"fen": fen, "san": None, "uci": None}]
            for uci in moves:
                move = chess.Move.from_uci(uci)
                san = board.san(move)
                board.push(move)
                positions.append({"fen": board.fen(), "san": san, "uci": uci})
            examples.append(positions)
        notes = MIDDLEGAMES.get(lesson_id) or CONCEPT_NOTES.get(lesson_id)
        if notes:
            recognition, plan, defense = notes[:3]
            transition = notes[3] if len(notes) > 3 else lesson.examples[1].explanation
        else:
            recognition = lesson.idea
            plan = GAMBIT_THEORY.get(lesson_id) or lesson.theory or lesson.examples[0].explanation
            defense = lesson.caution
            transition = lesson.examples[1].explanation
        return [
            chapter("1 · Recognise the idea", [recognition, lesson.idea], examples[0],
                    "What feature of the position makes the idea possible?", recognition),
            chapter("2 · Understand the plan", [plan, GAMBIT_THEORY.get(lesson_id), lesson.examples[0].explanation], examples[0],
                    "What does the example move achieve?", lesson.examples[0].explanation),
            chapter("3 · Test the defence", [defense, lesson.caution], examples[1],
                    "What could change the evaluation of the plan?", defense),
            chapter("4 · Compare the second position", [transition, lesson.examples[1].explanation], examples[1],
                    "How would you use the idea in a new position?", transition),
            chapter("5 · Prepare for practice", [plan, "Set up the position mentally. Name the target, the opponent's strongest reply and the feature you expect to remain after the exchange."], examples[0],
                    "What would make you abandon the plan?", defense),
        ]
    raise CoachError(404, "Study course not found")
