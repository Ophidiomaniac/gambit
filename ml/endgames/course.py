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

# Each position is an authored study start. The engine checks the continuation at play time.
COURSES = (
    ("queen-mate", "King and queen mate", "Coordinate the queen and king to restrict the enemy king without stalemate.",
     ("8/8/8/4k3/8/4K3/6Q1/8 w - - 0 1", "8/8/3k4/8/3K4/8/1Q6/8 w - - 0 1", "8/8/8/3k4/8/3K4/7Q/8 w - - 0 1")),
    ("rook-mate", "King and rook mate", "Cut off the king with the rook and bring your king closer before shrinking the box.",
     ("8/8/4k3/8/4K3/8/1R6/8 w - - 0 1", "8/3k4/8/3K4/8/8/6R1/8 w - - 0 1", "7k/8/5K2/8/8/8/1R6/8 w - - 0 1")),
    ("opposition", "King opposition", "Use the kings and pawn tempi to gain access to key squares.",
     ("8/4k3/8/4K3/4P3/8/8/8 w - - 0 1", "8/3k4/8/3K4/3P4/8/8/8 b - - 0 1", "8/2k5/8/2K5/2P5/8/8/8 w - - 0 1")),
    ("pawn-race", "Pawn endings and races", "Count tempi, identify passed pawns and check whether the king can catch them.",
     ("8/5k2/8/2P5/5K2/8/6p1/8 w - - 0 1", "8/6k1/8/1P6/6K1/8/5p2/8 w - - 0 1", "8/8/4k3/1P6/5K2/6p1/8/8 w - - 0 1")),
    ("rook-activity", "Active rook endings", "Activate the rook, attack pawns from the side or rear and keep the king active.",
     ("8/5pk1/6p1/8/3R4/6P1/5PK1/7r w - - 0 1", "8/5pk1/6p1/8/2R5/5P2/6K1/2r5 w - - 0 1", "8/5pk1/6p1/8/4R3/5P2/6K1/r7 w - - 0 1")),
    ("minor-ending", "Minor-piece endings", "Improve the minor piece and king, and watch pawn weaknesses and passed pawns.",
     ("8/5pk1/6p1/8/2B5/5P2/6K1/4n3 w - - 0 1", "8/5pk1/6p1/8/3N4/5P2/6K1/4b3 w - - 0 1", "8/4pk2/6p1/8/3B4/5P2/6K1/2b5 w - - 0 1")),
)
COURSES += (
    ("ladder-mate", "Ladder mate",
     "Use two rooks to cut off successive ranks or files and drive the king to the edge.",
     ("8/1R6/8/8/8/8/8/1R2K1k1 w - - 0 1",
      "8/1R6/5R2/8/8/8/8/4K1k1 w - - 0 1",
      "8/8/8/8/8/8/7R/k1K4R w - - 0 1")),
    ("bishop-pair-mate", "Two bishops and king mate",
     "Coordinate bishops on opposite colours with your king to confine the enemy king.",
     ("8/8/8/8/8/8/7B/k1K4B w - - 0 1",
      "8/8/6B1/8/5B2/8/2K5/k7 w - - 0 1",
      "8/8/8/5B2/8/4B3/8/5K1k w - - 0 1")),
    ("bishop-knight-mate", "Bishop and knight mate",
     "Drive the king toward a corner controlled by your bishop, coordinating the knight and king.",
     ("1B6/8/8/8/8/8/k1KN4/8 w - - 0 1",
      "8/8/8/8/8/8/2KB4/k3N3 w - - 0 1",
      "3B4/8/8/8/2N5/1K6/8/1k6 w - - 0 1")),
    ("two-knights-mate", "Two knights mating patterns",
     "Recognise mating patterns with two knights. They cannot force mate against a lone king.",
     ("8/8/8/8/6N1/3N4/8/5K1k w - - 0 1",
      "8/8/8/8/4N3/5N1K/8/7k w - - 0 1",
      "8/8/8/8/6N1/5NK1/8/7k w - - 0 1")),
)
TECHNIQUES = {
    "ladder-mate": "Keep the rooks far enough apart to protect one another. Alternate checks to shrink the king's space, and avoid stalemate.",
    "bishop-pair-mate": "The bishops cover both square colours. Use the king to close escape squares, then move the bishops forward without giving up control.",
    "bishop-knight-mate": "The bishop controls only one colour. Use the king and knight to steer the defender toward a matching corner, checking for stalemate.",
    "two-knights-mate": "A lone king can avoid a forced mate against two knights. These positions teach the mating net when the defender is already trapped. An enemy pawn can sometimes change the theory.",
}
from ml.endgames.extended import COURSES as EXTRA_COURSES, BLACK_STUDIES
COURSES += EXTRA_COURSES
BY_ID = {c[0]: c for c in COURSES}
STAGES = ("Recognise the ending", "Build the technique", "Check the defence",
          "Compare positions", "Transfer the technique", "Guided practice",
          "Practice", "Challenges", "Mastery")
TECHNIQUES.update({
 "lucena": "Use a rook check or a cut-off to bring your king toward the pawn. A rook placed on the fourth rank can shield the king from side checks.",
 "philidor": "Keep the rook on the sixth rank while the attacking king is in front of its pawn. When the pawn advances, switch to checks from behind if available.",
 "rook-passer": "Compare checks with placing the rook behind the passed pawn. Keep the rook active and calculate whether the king can support promotion.",
 "opposite-bishops": "Block the pawn on a square the enemy bishop cannot attack. Look for a second weakness or an outside passed pawn before advancing.",
 "wrong-bishop": "Keep the king in the promotion corner if possible. The attacking bishop cannot drive your king off a corner of the opposite colour.",
 "queen-pawn": "Bring the king closer while checking for promotion and stalemate. A rook pawn or bishop pawn can create a stalemate trap near the corner.",
 "triangulation": "Look for a king route that returns to the same position in three moves while the opposing king cannot match it. Check all pawn moves before relying on the tempo.",
 "connected-passers": "Keep the pawns supporting one another and bring the king forward. Calculate captures and promotion races before pushing either pawn.",
 "rook-versus-pawn": "Keep the rook active against the pawn. Check the promotion square and whether a side check can stop the pawn without losing the rook.",
})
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
    return {"stage": stage, "stages": list(STAGES), "completed": [int(k) for k,v in data["stages"].items() if v["done"]],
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
        at = data["stage"] if stage is None else stage
        if not 0 <= at < len(STAGES): raise CoachError(422, "Invalid stage")
        state = {**state_for(course, at), **data["stages"].get(str(at), {})}
        feedback = ""
        if action == "reset":
            state = state_for(course, at)
        elif action == "next":
            if at < 5: state["done"] = True
            if not state["done"]: raise CoachError(422, "Complete this stage first")
            data["stages"][str(at)] = state
            at = min(at+1, len(STAGES)-1)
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
        if all(data["stages"].get(str(i), {}).get("done") for i in range(len(STAGES))):
            complete_event(db, course_id, "lesson")
        row.details = data
        db.commit()
        return view(course, at, state, data, feedback)


def complete_event(db, course_id, mode):
    key = f"endgame:{course_id}:{mode}"
    if not db.scalar(select(Activity.id).where(Activity.event_key == key)):
        db.add(Activity(event_key=key, kind=f"endgame_{mode}_completed", count=1, details={"course": course_id}))
