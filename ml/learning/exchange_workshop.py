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

LESSON_ID = "exchange-workshop"
MODES = ("read", "guided", "practice", "challenge")
STAGES = tuple(f"{name} · {label}" for name, _ in MODULES for label in
               ("Study the decision", "Compare a second position", "Guided practice", "Independent challenge"))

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
        raise CoachError(422, "Invalid workshop stage")
    state = {"done": False, "answered": False, "attempts": 0, **data["stages"].get(str(at), {})}
    mode = MODES[at % 4]
    title, setup, main, alt, why, contrast, question, hint = MODULES[at // 4][1][at % 4]
    line, alternative = positions(setup, main), positions(setup, alt)
    root = chess.Board(line[0]["fen"])
    feedback, wrong = "", False
    if action == "reset":
        state = {"done": False, "answered": False, "attempts": 0}
    elif action == "next":
        if mode in ("read", "guided"):
            state["done"] = True
        if not state["done"]:
            raise CoachError(422, "Complete this position first")
        data["stages"][str(at)] = state
        at = min(at + 1, len(STAGES) - 1)
        state = {"done": False, "answered": False, "attempts": 0, **data["stages"].get(str(at), {})}
        mode = MODES[at % 4]
        title, setup, main, alt, why, contrast, question, hint = MODULES[at // 4][1][at % 4]
        line, alternative = positions(setup, main), positions(setup, alt)
        root = chess.Board(line[0]["fen"])
    elif action == "move":
        if mode not in ("practice", "challenge") or state["answered"] or not move:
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
            if move == alternative[1]["uci"]:
                feedback = contrast + " Try the decision requested in this exercise."
            else:
                feedback = "That move is legal. Recheck the question and compare the position after the opponent's reply."
    elif action != "open":
        raise CoachError(422, "Unknown workshop action")
    data["stages"][str(at)] = state
    data["stage"] = at
    completed = [int(k) for k, v in data["stages"].items() if v.get("done")]
    if len(completed) == len(STAGES):
        event = "learning-complete:" + LESSON_ID
        if not db.scalar(select(Activity.id).where(Activity.event_key == event)):
            db.add(Activity(event_key=event, kind="learning_lesson_completed", count=1,
                            details={"lesson": LESSON_ID, "category": "midgame"}))
    row.details = data
    db.commit()
    reveal = mode in ("read", "guided") or state["answered"]
    return {"stage": at, "stages": list(STAGES), "completed": completed, "mode": mode,
            "title": title, "question": question, "intro": INTRODUCTIONS[at // 4] if mode == "read" else "", "fen": line[0]["fen"],
            "colour": "white" if root.turn else "black", "line": line if reveal else line[:1],
            "alternative": alternative if reveal else [], "why": why if reveal else "",
            "contrast": contrast if reveal else "", "feedback": feedback,
            "hint": hint if mode == "practice" and not state["answered"] else None,
            "done": state["done"], "answered": state["answered"], "wrong": wrong,
            "attempts": state["attempts"]}
