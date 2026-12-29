"""Guided calculation masterclass with replayable, prechecked examples."""
from threading import Lock

import chess
from sqlalchemy import select

from app.models import Activity
from ml.coaching.service import CoachError
from ml.curriculum.progress import upgrade
from ml.learning.calculation_masterclass_data import MODULES
from ml.learning.calculation_masterclass_lines import LINES
from ml.learning.calculation_masterclass_theory import THEORY
from ml.learning.exchange_annotations import describe_line, read_position, step
from ml.learning.exchange_workshop import positions

LESSON_ID = "strong-moves-masterclass"
THEORY_COUNT = len(MODULES)
WORKED_START = THEORY_COUNT
CHALLENGE_START = WORKED_START + sum(len(cases) - 1 for _, cases in MODULES)
STAGES = (
    tuple("Theory · " + name for name, _ in MODULES)
    + tuple("Worked example · " + case[0] for _, cases in MODULES for case in cases[:-1])
    + tuple("Challenge · " + cases[-1][0] for _, cases in MODULES)
)
_lock = Lock()


def stage_case(stage):
    if stage < WORKED_START:
        group, mode, index = stage, "theory", 0
    elif stage < CHALLENGE_START:
        group, index = divmod(stage - WORKED_START, 3)
        mode = "worked"
    else:
        group, mode, index = stage - CHALLENGE_START, "challenge", 3
    return group, mode, MODULES[group][1][index]


def study_lines(case):
    fen, main, alternative = LINES[case[0]]
    return positions(fen, main), positions(fen, alternative)


def reading_steps(group, mode, case, line, alternative):
    from ml.curriculum.screened import line_review
    if mode == "theory":
        return [step(title, body, line[:1]) for title, body in THEORY[group]]
    _, _, _, _, why, contrast, question, _ = case
    return [
        step("Read the position", read_position(line, question, group), line[:1]),
        step("Calculate the candidate", why + " " + describe_line(line) + line_review("concept", "strong-moves-masterclass", line), line),
        step("Test the alternative", contrast + " " + describe_line(alternative) + line_review("concept", "strong-moves-masterclass", alternative), alternative),
        step("Apply the routine", THEORY[group][-1][1], line[:1]),
    ]


def session(db, action, stage=None, move=None):
    with _lock:
        return _session(db, action, stage, move)


def _session(db, action, stage, move):
    key = "learning:" + LESSON_ID
    row = db.scalar(select(Activity).where(Activity.event_key == key).with_for_update())
    if not row:
        row = Activity(event_key=key, kind="learning_progress", count=1,
                       details={"curriculum_version": 2, "stage": 0, "stages": {}})
        db.add(row)
        db.flush()
    data = upgrade(row.details)
    at = data["stage"] if stage is None else stage
    if not 0 <= at < len(STAGES):
        raise CoachError(422, "Invalid masterclass stage")
    state = {"done": False, "answered": False, "attempts": 0, **data["stages"].get(str(at), {})}
    group, mode, case = stage_case(at)
    line, alternative = study_lines(case)
    root = chess.Board(line[0]["fen"])
    feedback, wrong = "", False
    if action == "reset":
        if mode != "challenge":
            raise CoachError(422, "Only challenges can be restarted")
        state = {"done": state["done"], "answered": False, "attempts": 0}
    elif action == "next":
        if mode in ("theory", "worked"):
            state["done"] = True
        if not state["done"]:
            raise CoachError(422, "Complete this challenge first")
        data["stages"][str(at)] = state
        at = min(at + 1, len(STAGES) - 1)
        state = {"done": False, "answered": False, "attempts": 0, **data["stages"].get(str(at), {})}
        group, mode, case = stage_case(at)
        line, alternative = study_lines(case)
        root = chess.Board(line[0]["fen"])
    elif action == "move":
        if mode != "challenge" or state["answered"] or not move:
            raise CoachError(422, "No move is expected")
        try:
            chosen = chess.Move.from_uci(move)
        except ValueError as exc:
            raise CoachError(422, "Invalid move") from exc
        if chosen not in root.legal_moves:
            raise CoachError(422, "Choose a legal move")
        state["attempts"] += 1
        if move == line[1]["uci"]:
            state["answered"] = state["done"] = True
            feedback = case[4]
        else:
            wrong = True
            feedback = "Compare that move with the question and the opponent's strongest reply. You can try again."
    elif action != "open":
        raise CoachError(422, "Unknown masterclass action")
    data["stages"][str(at)] = state
    data["stage"] = at
    completed = sorted(int(k) for k, v in data["stages"].items() if v.get("done"))
    if len(completed) == len(STAGES):
        event = "learning-complete:" + LESSON_ID
        if not db.scalar(select(Activity.id).where(Activity.event_key == event)):
            db.add(Activity(event_key=event, kind="learning_lesson_completed", count=1,
                            details={"lesson": LESSON_ID, "category": "calculation"}))
    row.details = data
    db.commit()
    reveal = mode != "challenge" or state["answered"]
    return {"stage": at, "stages": list(STAGES), "completed": completed, "mode": mode,
            "group": MODULES[group][0], "title": MODULES[group][0] if mode == "theory" else case[0],
            "question": case[6] if mode != "theory" else "", "fen": line[0]["fen"],
            "colour": "white" if root.turn else "black",
            "steps": reading_steps(group, mode, case, line, alternative) if reveal else [],
            "feedback": feedback, "done": state["done"], "answered": state["answered"],
            "wrong": wrong, "attempts": state["attempts"]}
