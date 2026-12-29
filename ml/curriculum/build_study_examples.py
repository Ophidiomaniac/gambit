"""Build replayable study cases from the authored curriculum.

Run inside the backend container with --stdout, then merge the result into
content.json. Opening and concept lines come from the catalogue. Endgame
continuations are checked by Stockfish. The generated cases remain editable.
"""
import json
import chess
import chess.engine
from ml.curriculum.content import CONTENT
from ml.curriculum.notes import OPENINGS, ENDGAMES, MIDDLEGAMES, CONCEPT_NOTES
from ml.openings.course import BY_ID as OPENINGS_BY_ID
from ml.openings.details import DETAILS
from ml.endgames.course import BY_ID as ENDGAMES_BY_ID
from ml.learning.catalog import BY_ID as CONCEPTS
from ml.learning.courses import compiled
from ml.learning.drills import EXTRA
from ml.endgames import engine

LABELS = ("Recognise the idea", "Understand the plan", "Test the defence",
          "Compare positions", "Transfer the idea", "Guided example")


def line_frames(board, moves):
    board = board.copy(stack=False)
    frames = [{"fen": board.fen(), "san": None, "uci": None}]
    for move in moves:
        if move not in board.legal_moves:
            break
        san = board.san(move)
        board.push(move)
        frames.append({"fen": board.fen(), "san": san, "uci": move.uci()})
    return frames


def from_sans(setup, line):
    board = chess.Board(setup[4:]) if setup.startswith("fen:") else chess.Board()
    if not setup.startswith("fen:"):
        for san in setup.split():
            board.push_san(san)
    moves = []
    for san in line.split():
        move = board.parse_san(san)
        moves.append(move)
        board.push(move)
    return moves


def candidates(board, moves, note, origin):
    frames = line_frames(board, moves)
    result = []
    for i in range(len(frames)-1):
        # Keep the decision and a short continuation visible.
        result.append({"fen": frames[i]["fen"], "moves": [f["uci"] for f in frames[i+1:i+5]],
                       "note": note, "origin": origin, "offset": i})
    return result


def position_key(fen):
    return " ".join(fen.split()[:4])


def choose(groups, notes):
    chosen, seen, used = [], set(), set()
    for stage in range(6):
        options = []
        for group_index, group in enumerate(groups):
            for c in group:
                key = position_key(c["fen"])
                if key in seen:
                    continue
                # Prefer a fresh source line, then a root rather than a later
                # frame. Rotation avoids showing the same variation first.
                score = (int(group_index in used), c["offset"], (group_index-stage) % len(groups))
                options.append((score, group_index, c))
        if not options:
            break
        _, group_index, case = min(options, key=lambda x: x[0])
        seen.add(position_key(case["fen"]))
        used.add(group_index)
        chosen.append({"title": LABELS[stage], "fen": case["fen"], "moves": case["moves"],
                       "source_note": case["note"], "offset": case["offset"], "teaching_point": notes[min(stage, len(notes)-1)]})
    return chosen


def opening_cases(ident, lesson):
    structure, plan, comparison, variants, challenges = DETAILS[ident]
    recognition, preparation, defence, transition = OPENINGS[ident]
    notes = [recognition, plan, defence, comparison, transition, preparation]
    lines = list(lesson.lines) + list(variants) + list(challenges)
    groups = []
    for n, line in enumerate(dict.fromkeys(lines)):
        board = chess.Board()
        moves = []
        for san in line.split():
            move = board.parse_san(san)
            moves.append(move)
            board.push(move)
        # Start after the first few moves so the opening is identifiable.
        common = 0
        if n:
            main = lesson.lines[0].split()
            for a, b in zip(line.split(), main):
                if a != b: break
                common += 1
        start = min(max(2, common if n else 4), max(0, len(moves)-1))
        board = chess.Board()
        for move in moves[:start]:
            board.push(move)
        groups.append(candidates(board, moves[start:], plan if n == 0 else defence, line))
    return choose(groups, notes)


def concept_cases(ident, lesson):
    if ident == "minor-piece-decisions":
        entries = CONTENT["study_notes"]["minor_piece_decisions"]
        groups = []
        for item in entries:
            ex = item["example"]
            board = chess.Board(ex["setup"][4:]) if ex["setup"].startswith("fen:") else chess.Board()
            if not ex["setup"].startswith("fen:"):
                for san in ex["setup"].split(): board.push_san(san)
            moves = []
            for san in ex["line"].split():
                m = board.parse_san(san); moves.append(m); board.push(m)
            root = chess.Board(ex["setup"][4:]) if ex["setup"].startswith("fen:") else chess.Board()
            if not ex["setup"].startswith("fen:"):
                for san in ex["setup"].split(): root.push_san(san)
            groups.append(candidates(root, moves, " ".join(item["paragraphs"]), item["title"]))
        return choose(groups, [lesson.idea, lesson.theory or lesson.idea, lesson.caution,
                               lesson.idea, lesson.caution, lesson.theory or lesson.idea])
    notes = MIDDLEGAMES.get(ident) or CONCEPT_NOTES.get(ident)
    if notes:
        recognition, plan, defence = notes[:3]
        transition = notes[3] if len(notes) > 3 else lesson.caution
    else:
        recognition, plan, defence, transition = lesson.idea, lesson.theory or lesson.idea, lesson.caution, lesson.caution
    groups = []
    for example in tuple(lesson.examples) + tuple(EXTRA.get(ident, ())):
        fen, _, ucis = compiled(example)
        board = chess.Board(fen)
        moves = [chess.Move.from_uci(u) for u in ucis]
        # A continuation is a different decision position. Prefer independent
        # authored examples before using later decisions in the same line.
        groups.append(candidates(board, moves, example.explanation, example.setup + example.line))
    notes = [recognition, plan, defence, transition, lesson.caution, plan]
    result = choose(groups, notes)
    if len(result) < 6:
        with engine.session() as sf:
            for example in tuple(lesson.examples) + tuple(EXTRA.get(ident, ())):
                fen, _, ucis = compiled(example)
                board = chess.Board(fen)
                moves = [chess.Move.from_uci(u) for u in ucis]
                for move in moves: board.push(move)
                if board.is_game_over(): continue
                pv = sf.analyse(board, chess.engine.Limit(depth=12)).get("pv", [])[:4]
                if pv:
                    root = chess.Board(fen)
                    groups.append(candidates(root, moves + pv, example.explanation, example.setup + example.line))
        result = choose(groups, notes)
    if len(result) < 6:
        for example in tuple(lesson.examples) + tuple(EXTRA.get(ident, ())):
            fen, _, ucis = compiled(example)
            root = chess.Board(fen)
            moves = [chess.Move.from_uci(u) for u in ucis]
            mirror = root.mirror()
            mirrored = [chess.Move(chess.square_mirror(m.from_square), chess.square_mirror(m.to_square), promotion=m.promotion) for m in moves]
            groups.append(candidates(mirror, mirrored, lesson.idea + " This is the colour-reversed version of the example.", "mirrored " + example.setup))
            if not example.setup.startswith("fen:"):
                earlier = chess.Board()
                setup_moves = []
                for san in example.setup.split():
                    m = earlier.parse_san(san); setup_moves.append(m); earlier.push(m)
                for back in range(1, min(4, len(setup_moves))+1):
                    start = chess.Board()
                    for m in setup_moves[:-back]: start.push(m)
                    groups.append(candidates(start, setup_moves[-back:] + moves, example.explanation, "lead-in " + example.setup))
        result = choose(groups, notes)
    return result


def endgame_cases(ident, course, sf):
    recognition, plan, caution = ENDGAMES[ident]
    groups = []
    for fen in course[3]:
        board = chess.Board(fen)
        info = sf.analyse(board, chess.engine.Limit(depth=14))
        moves = info.get("pv", [])[:8]
        if moves:
            groups.append(candidates(board, moves, plan, fen))
    return choose(groups, [recognition, plan, caution, caution, plan, plan])


def build():
    result = {"opening": {}, "endgame": {}, "concept": {}}
    for ident, lesson in OPENINGS_BY_ID.items():
        result["opening"][ident] = opening_cases(ident, lesson)
    for ident, lesson in CONCEPTS.items():
        if lesson.category != "fundamentals" and ident not in {"exchange-workshop", "strong-moves-masterclass", "self-analysis-masterclass"}:
            result["concept"][ident] = concept_cases(ident, lesson)
    with engine.session() as sf:
        for ident, course in ENDGAMES_BY_ID.items():
            result["endgame"][ident] = endgame_cases(ident, course, sf)
    return result


if __name__ == "__main__":
    print(json.dumps(build(), ensure_ascii=False))
