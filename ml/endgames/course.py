"""Guided endgame courses using locally verified Stockfish continuations."""
from functools import lru_cache
import os
import threading
import chess
import chess.engine
from ml.endgames import engine as endgame_engine
from ml.curriculum.progress import upgrade
from sqlalchemy import select

from app.models import Activity
from ml.coaching.exploration import move_description
from ml.coaching.service import CoachError

from ml.curriculum.content import CONTENT, frozen

COURSES = frozen(CONTENT["endgames"]["courses"])
TECHNIQUES = CONTENT["endgames"]["techniques"]
BY_ID = {c[0]: c for c in COURSES}
STAGES = ("Recognise the ending", "Build the technique", "Check the defence",
          "Compare positions", "Transfer the technique", "Guided practice",
          "Practice", "Challenges", "Mastery")
_lock = threading.Lock()


@lru_cache(maxsize=512)
def analysis(fen):
    try:
        with endgame_engine.session() as sf:
            infos = sf.analyse(chess.Board(fen), chess.engine.Limit(depth=15), multipv=3)
        return [(i["pv"][0].uci(), i["score"].white().score(mate_score=10000)) for i in infos if i.get("pv")]
    except (OSError, TimeoutError, chess.engine.EngineError, KeyError) as exc:
        raise CoachError(503, "Stockfish is unavailable for endgame practice") from exc


@lru_cache(maxsize=512)
def reply(fen, uci):
    try:
        with endgame_engine.session() as sf:
            info = sf.analyse(chess.Board(fen), chess.engine.Limit(depth=15), root_moves=[chess.Move.from_uci(uci)])
        pv = info.get("pv", [])
        return (info["score"].white().score(mate_score=10000), pv[1].uci() if len(pv) > 1 else None)
    except (OSError, TimeoutError, chess.engine.EngineError, KeyError) as exc:
        raise CoachError(503, "Stockfish could not check this move") from exc


def state_for(course, stage):
    return {"unit": 0, "path": [], "done": False, "attempts": 0, "correct": 0}


def positions(course, stage, state=None):
    previous = (state or {}).get("legacy_position")
    if previous in (2, 3, 4):
        return [course[3][{2: 0, 3: 1, 4: 2}[previous]]]
    if stage < 5: return []
    if stage == 5: return [course[3][0]]
    if stage == 6: return [course[3][1]]
    if stage == 7: return [course[3][2]]
    return [chess.Board(fen).mirror().fen() for fen in course[3][:2]]


def board_for(course, stage, state):
    fens = positions(course, stage, state)
    board = chess.Board(fens[min(state["unit"], len(fens)-1)] if fens else course[3][0])
    last = None
    for uci in state["path"]:
        board.push_uci(uci)
        last = uci
    return board, last


def view(course, stage, state, data, feedback=""):
    board, last = board_for(course, stage, state)
    expected = None
    if stage in (5, 6) and not state["done"] and not board.is_game_over():
        opts = analysis(board.fen())
        if opts: expected = board.san(chess.Move.from_uci(opts[0][0]))
    from ml.curriculum.study_layout import navigation, display_stages, active_stages
    return {**navigation("endgame", course[0]), "stage": stage, "stages": display_stages("endgame", course[0], STAGES), "completed": [int(k) for k,v in data["stages"].items() if v["done"] and int(k) in active_stages("endgame", course[0], len(STAGES))] ,
            "fen": board.fen(), "last_uci": last, "done": state["done"], "unit": state["unit"],
            "unit_count": len(positions(course, stage, state)), "attempts": state["attempts"], "correct": state["correct"],
            "coach": feedback or state.get("feedback") or TECHNIQUES.get(course[0], course[2]),
            "plan": course[2], "hint": expected}


def session(db, course_id, action, stage=None, uci=None):
    course = BY_ID.get(course_id)
    if not course: raise CoachError(404, "Endgame course not found")
    with _lock:
        key = "endgame-course:" + course_id
        row = db.scalar(select(Activity).where(Activity.event_key == key).with_for_update())
        if not row:
            row = Activity(event_key=key, kind="endgame_progress", count=1, details={"stage": 0, "stages": {}})
            db.add(row)
            db.flush()
        data = upgrade(row.details, endgame=True)
        from ml.curriculum.study_layout import next_stage, active_stages
        at = data["stage"] if stage is None else stage
        if 0 <= at < len(STAGES): at = next_stage("endgame", course_id, at, len(STAGES))
        if not 0 <= at < len(STAGES): raise CoachError(422, "Invalid stage")
        state = {**state_for(course, at), **data["stages"].get(str(at), {})}
        feedback = ""
        if action == "reset":
            state = state_for(course, at)
        elif action == "next":
            if at < 5: state["done"] = True
            if not state["done"]: raise CoachError(422, "Complete this stage first")
            data["stages"][str(at)] = state
            at = next_stage("endgame", course_id, at+1, len(STAGES))
            state = {**state_for(course, at), **data["stages"].get(str(at), {})}
        elif action == "move":
            if at < 5 or state["done"] or not uci: raise CoachError(422, "No move is expected")
            board, _ = board_for(course, at, state)
            try: move = chess.Move.from_uci(uci)
            except ValueError as exc: raise CoachError(422, "Invalid move") from exc
            if move not in board.legal_moves: raise CoachError(422, "Choose a legal move")
            opts = analysis(board.fen())
            if not opts: raise CoachError(422, "Position is complete")
            best, best_score = opts[0]
            score, opponent = reply(board.fen(), uci)
            sign = 1 if board.turn else -1
            # Scores are White-relative from Stockfish.
            correct = uci == best or score is not None and best_score is not None and (best_score-score)*sign <= 45
            state["attempts"] += 1
            if not correct:
                feedback = move_description(board, move) + " Try another move. " + (course[2] if at < 7 else "Look for a more effective continuation.")
            else:
                state["correct"] += 1
                feedback = move_description(board, move) + " " + TECHNIQUES.get(course_id, course[2])
                path = state["path"] + [uci]
                board.push(move)
                if opponent and not board.is_game_over() and chess.Move.from_uci(opponent) in board.legal_moves:
                    path.append(opponent)
                    board.push_uci(opponent)
                state["path"] = path
                if len(path) >= (3 if at in (7, 8) else 5) or board.is_game_over():
                    state["unit"] += 1
                    if state["unit"] >= len(positions(course, at, state)):
                        state["unit"] = len(positions(course, at, state))-1
                        state["done"] = True
                        if at == 7:
                            complete_event(db, course_id, "challenge")
                    else:
                        state["path"] = []
            state["feedback"] = feedback
        elif action != "open":
            raise CoachError(422, "Unknown action")
        data["stages"][str(at)] = state
        data["stage"] = at
        if all(data["stages"].get(str(i), {}).get("done") for i in active_stages("endgame", course_id, len(STAGES))):
            complete_event(db, course_id, "lesson")
        row.details = data
        db.commit()
        return view(course, at, state, data, feedback)


def complete_event(db, course_id, mode):
    key = f"endgame:{course_id}:{mode}"
    if not db.scalar(select(Activity.id).where(Activity.event_key == key)):
        db.add(Activity(event_key=key, kind=f"endgame_{mode}_completed", count=1, details={"course": course_id}))
