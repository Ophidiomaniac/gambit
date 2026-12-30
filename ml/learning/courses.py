"""Resumable guided studies for gambits, traps and middlegame strategy."""
from functools import lru_cache
import threading

import chess
from sqlalchemy import select

from app.models import Activity
from ml.coaching.exploration import move_description
from ml.coaching.service import CoachError
from ml.learning.catalog import BY_ID, LESSONS, GAMBIT_THEORY
from ml.learning.drills import EXTRA
from ml.curriculum.progress import upgrade
from ml.curriculum.difficulty import difficulty, easiest_first

STAGES = ("Recognise the idea", "Understand the plan", "Test the defence",
          "Compare positions", "Transfer the idea", "Guided example",
          "Guided practice", "Independent challenge", "Review")
READING = range(5)
_lock = threading.Lock()


@lru_cache(maxsize=128)
def compiled(example):
    if example.setup.startswith("fen:"):
        board = chess.Board(example.setup[4:])
        last = None
    else:
        board, last = chess.Board(), None
        for san in example.setup.split():
            move = board.parse_san(san)
            last = move.uci()
            board.push(move)
    if not board.is_valid():
        raise ValueError("Invalid lesson position")
    root = board.fen()
    line = []
    for san in example.line.split():
        move = board.parse_san(san)
        line.append(move.uci())
        board.push(move)
    return root, last, tuple(line)


def board_at(example, path):
    fen, last, line = compiled(example)
    board = chess.Board(fen)
    for uci in path:
        board.push_uci(uci)
        last = uci
    return board, last, line


def fresh():
    return {"path": [], "cursor": 0, "done": False, "attempts": 0, "correct": 0, "unit": 0}


def exercise(lesson, stage, state):
    unit = state.get("unit", 0)
    if stage in (6, 7) and unit and lesson.id in EXTRA:
        return EXTRA[lesson.id][stage - 6]
    return lesson.examples[1 if stage == 7 else 0]


def catalog(db, category=None):
    from ml.learning.exchange_workshop import STAGES as WORKSHOP_STAGES, upgrade_workshop
    from ml.learning.calculation_masterclass import STAGES as CALCULATION_STAGES
    from ml.learning.self_analysis import STAGES as SELF_ANALYSIS_STAGES
    progress = {row.event_key.removeprefix("learning:"): (upgrade_workshop(row.details) if row.event_key == "learning:exchange-workshop" else upgrade(row.details)) for row in
                db.scalars(select(Activity).where(Activity.kind == "learning_progress"))}
    totals = {"exchange-workshop": len(WORKSHOP_STAGES), "strong-moves-masterclass": len(CALCULATION_STAGES),
              "self-analysis-masterclass": len(SELF_ANALYSIS_STAGES)}
    from ml.curriculum.study_layout import active_stages
    return easiest_first([{"stage_total": len(active_stages("concept", lesson.id, totals.get(lesson.id, 9))), "id": lesson.id, "category": lesson.category, "track": lesson.track, "title": lesson.title, "idea": lesson.idea, "difficulty": difficulty(lesson.id),
             "started": lesson.id in progress, "stage": progress.get(lesson.id, {}).get("stage", 0),
             "completed": [int(k) for k, v in progress.get(lesson.id, {}).get("stages", {}).items() if v.get("done") and int(k) in active_stages("concept", lesson.id, totals.get(lesson.id, 9))]}
            for lesson in LESSONS if category is None or lesson.category == category])


def view(lesson, at, state, data, feedback="", wrong=False):
    example = exercise(lesson, at, state)
    _, _, line = compiled(example)
    path = list(state.get("path", []))
    if at == 5:
        path = list(line[:state["cursor"]])
    board, last, _ = board_at(example, path)
    root = chess.Board(compiled(example)[0])
    if at in READING or at == 8:
        coach = lesson.idea if at != 8 else "Review the plan: " + lesson.idea
        reading = [{"title": "Key idea", "body": lesson.idea}]
        if lesson.id in GAMBIT_THEORY:
            reading.append({"title": "Defender's plan" if lesson.track == "counter" else "Why play it", "body": GAMBIT_THEORY[lesson.id]})
        elif lesson.theory:
            reading.append({"title": "Why it matters", "body": lesson.theory})
        reading.append({"title": "Watch for", "body": lesson.caution})
    elif at == 5:
        coach, reading = example.explanation, []
    else:
        coach = feedback or state.get("feedback") or (
            example.explanation if state["done"] else
            "Play the move that fits the plan." if at == 6 else "Apply the idea in this new position without a hint.")
        reading = []
    from ml.curriculum.study_layout import navigation, display_stages, active_stages
    return {**navigation("concept", lesson.id), "stage": at, "stages": display_stages("concept", lesson.id, STAGES), "completed": [int(k) for k, v in data["stages"].items() if v.get("done") and int(k) in active_stages("concept", lesson.id, len(STAGES))] ,
            "fen": board.fen(), "last_uci": last, "colour": "white" if root.turn else "black",
            "done": state["done"], "cursor": state["cursor"], "line_length": len(line),
            "attempts": state["attempts"], "correct": state["correct"], "coach": coach,
            "unit": state.get("unit", 0), "unit_count": 2 if at in (6, 7) and lesson.id in EXTRA else 1,
            "reading": reading, "hint": example.hint if at == 6 and not state["done"] else None,
            "wrong": wrong or state.get("wrong", False)}


def session(db, lesson_id, action, stage=None, move=None, reflection=None):
    if lesson_id == "self-analysis-masterclass":
        from ml.learning import self_analysis
        return self_analysis.session(db, action, stage, reflection)
    if lesson_id == "strong-moves-masterclass":
        from ml.learning import calculation_masterclass
        return calculation_masterclass.session(db, action, stage, move)
    if lesson_id == "exchange-workshop":
        from ml.learning import exchange_workshop
        return exchange_workshop.session(db, action, stage, move)
    lesson = BY_ID.get(lesson_id)
    if not lesson:
        raise CoachError(404, "Learning lesson not found")
    with _lock:
        key = "learning:" + lesson_id
        row = db.scalar(select(Activity).where(Activity.event_key == key).with_for_update())
        if not row:
            row = Activity(event_key=key, kind="learning_progress", count=1, details={"stage": 0, "stages": {}})
            db.add(row)
            db.flush()
        data = upgrade(row.details)
        from ml.curriculum.study_layout import next_stage, active_stages
        at = data["stage"] if stage is None else stage
        if 0 <= at < len(STAGES): at = next_stage("concept", lesson_id, at, len(STAGES))
        if not 0 <= at < len(STAGES):
            raise CoachError(422, "Invalid learning stage")
        state = {**fresh(), **data["stages"].get(str(at), {})}
        example = exercise(lesson, at, state)
        _, _, line = compiled(example)
        feedback, wrong = "", False
        if action == "reset":
            state = fresh()
        elif action in ("forward", "back"):
            if at != 5:
                raise CoachError(422, "Replay controls are available in the guided example")
            state["cursor"] = max(0, min(len(line), state["cursor"] + (1 if action == "forward" else -1)))
            if state["cursor"] == len(line):
                state["done"] = True
        elif action in ("next", "finish_study"):
            if action == "finish_study":
                if at != 5:
                    raise CoachError(422, "No guided study to finish")
                state["done"] = True
            if at in READING or at == 8:
                state["done"] = True
            if not state["done"]:
                raise CoachError(422, "Complete this stage first")
            data["stages"][str(at)] = state
            at = next_stage("concept", lesson_id, at+1, len(STAGES))
            state = {**fresh(), **data["stages"].get(str(at), {})}
        elif action == "move":
            if at not in (6, 7) or state["done"] or not move:
                raise CoachError(422, "No move is expected")
            board, _, _ = board_at(example, state["path"])
            try:
                chosen = chess.Move.from_uci(move)
            except ValueError as exc:
                raise CoachError(422, "Invalid move") from exc
            if chosen not in board.legal_moves:
                raise CoachError(422, "Choose a legal move")
            state["attempts"] += 1
            index = len(state["path"])
            if move != line[index]:
                wrong = True
                feedback = move_description(board, chosen) + " This differs from the study line. Reconsider the lesson's goal and try again."
                if at == 6:
                    feedback += " " + example.hint
            else:
                state["correct"] += 1
                feedback = move_description(board, chosen) + " " + example.explanation
                path = list(state["path"]) + [move]
                board.push(chosen)
                while len(path) < len(line) and board.turn != chess.Board(compiled(example)[0]).turn:
                    board.push_uci(line[len(path)])
                    path.append(line[len(path)])
                state["path"] = path
                state["done"] = len(path) == len(line)
                if state["done"] and at in (6, 7) and lesson_id in EXTRA and not state.get("unit", 0):
                    state["unit"] = 1
                    state["path"] = []
                    state["done"] = False
                    feedback += " Next, apply the idea in a new position."
            state["feedback"], state["wrong"] = feedback, wrong
        elif action != "open":
            raise CoachError(422, "Unknown learning action")
        data["stages"][str(at)] = state
        data["stage"] = at
        if all(data["stages"].get(str(i), {}).get("done") for i in active_stages("concept", lesson_id, len(STAGES))):
            event_key = "learning-complete:" + lesson_id
            if not db.scalar(select(Activity.id).where(Activity.event_key == event_key)):
                db.add(Activity(event_key=event_key, kind="learning_lesson_completed", count=1,
                                details={"lesson": lesson_id, "category": lesson.category}))
        row.details = data
        db.commit()
        result = view(lesson, at, state, data, feedback if action == "move" else "", wrong)
        if at in (5, 6, 7) and not state["done"]:
            from ml.curriculum import verify
            fen, _, moves = compiled(example)
            path = list(moves[:state["cursor"]]) if at == 5 else state["path"]
            if len(path) < len(moves):
                board, _, _ = board_at(example, path)
                result["coach"] += verify.advice(db, "concept", lesson.id, board,
                                                  chess.Move.from_uci(moves[len(path)]))
        return result
