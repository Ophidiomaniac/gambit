"""Guided exchange decisions with authored, replayable comparison lines."""
import chess
from functools import lru_cache
from sqlalchemy import select
from app.models import Activity
from ml.coaching.service import CoachError
from ml.curriculum.progress import upgrade
from ml.learning.exchange_data import MODULES, INTRODUCTIONS
from threading import Lock

_lock = Lock()

from ml.learning.exchange_theory import THEORY

LESSON_ID = "exchange-workshop"
WORKSHOP_VERSION = 3
THEORY_COUNT = len(MODULES)
WORKED_START = THEORY_COUNT
CHALLENGE_START = WORKED_START + sum(len(cases)-1 for _, cases in MODULES)
STAGES = (
    tuple("Theory · " + name for name, _ in MODULES)
    + tuple("Worked example · " + case[0] for _, cases in MODULES for case in cases[:-1])
    + tuple("Challenge · " + cases[-1][0] for _, cases in MODULES)
)


def stage_case(stage):
    if stage < WORKED_START:
        group, mode, index = stage, "theory", 0
    elif stage < CHALLENGE_START:
        group, index = divmod(stage - WORKED_START, 3)
        mode = "worked"
    else:
        group, mode, index = stage - CHALLENGE_START, "challenge", 3
    return group, mode, MODULES[group][1][index]


def upgrade_workshop(details):
    data = upgrade(details)
    if details.get("workshop_version") == WORKSHOP_VERSION:
        return {**data, "workshop_version": WORKSHOP_VERSION}
    # The original workshop interleaved three examples and a challenge per module.
    def mapped(old):
        group, mode = divmod(max(0, min(23, int(old))), 4)
        return CHALLENGE_START + group if mode == 3 else WORKED_START + group * 3 + mode
    stages = {str(mapped(k)): dict(v) for k, v in data.get("stages", {}).items()
              if str(k).isdigit() and 0 <= int(k) < 24}
    return {"curriculum_version": data["curriculum_version"], "workshop_version": WORKSHOP_VERSION,
            "stage": mapped(data.get("stage", 0)), "stages": stages}


@lru_cache(maxsize=128)
def positions(setup, line):
    board = chess.Board(setup) if "/" in setup else chess.Board()
    if "/" not in setup:
        for san in setup.split():
            board.push_san(san)
    if not board.is_valid():
        raise ValueError("Invalid workshop position")
    result = [{"fen": board.fen(), "san": None, "uci": None}]
    for san in line.split():
        move = board.parse_san(san)
        actual = board.san(move)
        board.push(move)
        result.append({"fen": board.fen(), "san": actual, "uci": move.uci()})
    return result

def session(db, action, stage=None, move=None):
    with _lock:
        return _session(db, action, stage, move)

def _session(db, action, stage=None, move=None):
    from ml.learning.exchange_annotations import theory_steps, worked_steps
    key = "learning:" + LESSON_ID
    row = db.scalar(select(Activity).where(Activity.event_key == key).with_for_update())
    if not row:
        row = Activity(event_key=key, kind="learning_progress", count=1,
                       details={"curriculum_version": 2, "workshop_version": WORKSHOP_VERSION,
                                "stage": 0, "stages": {}})
        db.add(row)
        db.flush()
    data = upgrade_workshop(row.details)
    at = data["stage"] if stage is None else stage
    if not 0 <= at < len(STAGES):
        raise CoachError(422, "Invalid workshop stage")
    state = {"done": False, "answered": False, "attempts": 0, **data["stages"].get(str(at), {})}
    group, mode, case = stage_case(at)
    title, setup, main, alt, why, contrast, question, hint = case
    line, alternative = positions(setup, main), positions(setup, alt)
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
        title, setup, main, alt, why, contrast, question, hint = case
        line, alternative = positions(setup, main), positions(setup, alt)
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
            feedback = why
        else:
            wrong = True
            feedback = (contrast + " Try the decision requested in this challenge."
                        if move == alternative[1]["uci"] else
                        "That move is legal. Recheck the question and compare the opponent's forcing replies.")
    elif action != "open":
        raise CoachError(422, "Unknown workshop action")
    data["stages"][str(at)] = state
    data["stage"] = at
    completed = sorted(int(k) for k, v in data["stages"].items() if v.get("done"))
    if len(completed) == len(STAGES):
        event = "learning-complete:" + LESSON_ID
        if not db.scalar(select(Activity.id).where(Activity.event_key == event)):
            db.add(Activity(event_key=event, kind="learning_lesson_completed", count=1,
                            details={"lesson": LESSON_ID, "category": "midgame"}))
    row.details = data
    db.commit()
    reveal = mode != "challenge" or state["answered"]
    if mode == "theory":
        steps = theory_steps(group, line)
        title = MODULES[group][0]
    else:
        steps = worked_steps(group, case, line, alternative) if reveal else []
    return {"stage": at, "stages": list(STAGES), "completed": completed, "mode": mode,
            "group": MODULES[group][0], "title": title, "question": question if mode != "theory" else "",
            "fen": line[0]["fen"], "colour": "white" if root.turn else "black",
            "steps": steps, "feedback": feedback, "hint": hint if mode == "challenge" and state["answered"] else None,
            "done": state["done"], "answered": state["answered"], "wrong": wrong, "attempts": state["attempts"]}
