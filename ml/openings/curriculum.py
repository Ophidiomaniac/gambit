"""Resumable guided opening curriculum and opening-only final games."""
from dataclasses import dataclass
import chess
import chess.engine
import os
from sqlalchemy import select

from app.models import Activity
from ml.openings.course import BY_ID
from ml.openings.details import DETAILS, GAMBIT_NOTES, BRANCHES
from ml.openings.extra import LINE_NOTES, TACTICAL_BRANCHES
from ml.openings.videos import playlist
from ml.curriculum.content import CONTENT, frozen
from ml.coaching.exploration import move_description
from ml.coaching.human_steps import current_rating
from ml.coaching.service import CoachError
from ml.human import maia
from ml.coaching import llm, coach_chain, board_tactics
from ml.coaching.exploration import plain_coach_text

STAGES = ("Introduction", "Compare openings", "Main line", "Main-line practice",
          "Variations", "Variation practice", "Respond to threats", "Middlegame transition",
          "Challenges", "Final opening game", "Optional videos")
READING = {0, 1, 7, 10}
GUIDED = {2, 4}
# The moves needed to establish each opening before Maia takes over.
IDENTITY_PLIES = {"scotch": 5, "vienna": 3, "slav": 4, "scandinavian": 2,
                  "italian": 5, "ruy": 5, "sicilian": 2, "french": 2,
                  "caro": 2, "queens": 3, "london": 5, "kings": 4,
                  "reti": 3, "bishops": 3, "two-knights": 6, "deutz": 9, "rousseau": 6,
                  "ponziani": 5, "nimzo-indian": 4, "czech": 4, "alapin": 3}


def moves_for(line):
    board, moves = chess.Board(), []
    for san in line.split():
        move = board.parse_san(san)
        moves.append(move.uci())
        board.push(move)
    return moves


def stages_for(lesson):
    return STAGES if playlist(lesson.id) else STAGES[:-1]


def units(lesson, stage):
    details = DETAILS[lesson.id]
    main = moves_for(lesson.lines[0])
    variants = [moves_for(l) for l in details[3]]
    unseen = [moves_for(l) for l in details[4]]
    side = lesson.colour == "white"
    if stage == 2:
        return [{"line": main, "start": 0}]
    if stage == 4:
        return [{"line": line, "start": 0} for line in variants]
    if stage not in (3, 5, 6, 8):
        return []
    lines = [main] if stage == 3 else variants if stage in (5, 6) else unseen
    def position_keys(line):
        board = chess.Board()
        keys = []
        for uci in line:
            keys.append(" ".join(board.fen().split()[:4]))
            board.push_uci(uci)
        return keys

    known = set(k for line in [main] + variants for k in position_keys(line))
    main_keys = position_keys(main)
    groups = []
    for line in lines:
        board = chess.Board()
        group = []
        for ply, uci in enumerate(line):
            key = " ".join(board.fen().split()[:4])
            if board.turn == side and ply >= 2:
                # Start response drills immediately after an opponent deviation.
                eligible = stage != 6 or (ply > 0 and
                    (ply > len(main) or line[ply-1] != main[ply-1]))
                if stage == 8:
                    eligible = key not in known
                if eligible:
                    group.append({"line": line, "start": ply, "single": True, "key": key})
            board.push_uci(uci)
        groups.append(group)
    result, seen = [], set()
    # Alternate variations so a single line does not fill the entire drill.
    for i in range(max((len(g) for g in groups), default=0)):
        for group in groups:
            if i < len(group) and group[i]["key"] not in seen:
                result.append(group[i])
                seen.add(group[i]["key"])
    return result[:6 if stage == 8 else 5]


def initial_unit(unit):
    return unit["line"][:unit["start"]]


def board_at(path):
    board = chess.Board()
    for uci in path:
        move = chess.Move.from_uci(uci)
        if move not in board.legal_moves:
            raise CoachError(422, "Invalid saved position")
        board.push(move)
    return board


def auto_reply(path, line, side):
    board = board_at(path)
    while len(path) < len(line) and board.turn != side:
        board.push_uci(line[len(path)])
        path.append(line[len(path)])
    return path


def progress_row(db, lesson_id):
    key = "course:" + lesson_id
    row = db.scalar(select(Activity).where(Activity.event_key == key).with_for_update())
    if not row:
        row = Activity(event_key=key, kind="course_progress", count=1,
                       details={"stage": 0, "stages": {}})
        db.add(row)
        db.flush()
    return row


def stage_state(lesson, stage):
    result = {"unit": 0, "path": [], "done": False, "attempts": 0, "correct": 0}
    options = units(lesson, stage)
    if options:
        result["path"] = auto_reply(initial_unit(options[0]), options[0]["line"], lesson.colour == "white")
    if stage == 9:
        side = lesson.colour == "white"
        result["path"] = [] if side else [moves_for(lesson.lines[0])[0]]
    return result


def reading(lesson, stage):
    structure, plan, comparison, _, _ = DETAILS[lesson.id]
    return {
      0: [{"title": "Pawn structure", "body": structure}, {"title": "Basic plan", "body": plan}],
      1: [{"title": "Compare the ideas", "body": comparison}],
      7: [{"title": "From opening to middlegame", "body": plan},
          {"title": "What to look for", "body": "Check king safety, loose pieces and pawn breaks before choosing a plan. " + structure}],
      10: [{"title": "Optional video playlist", "body": "These videos are optional extra explanations. Choose any video and use the YouTube player controls. If you are signed in to YouTube in this browser, the embedded player may use that session. Open in YouTube is available if you want the full signed-in experience."}],
    }.get(stage, []) + ([{"title": "Gambit idea", "body": GAMBIT_NOTES[lesson.id]}]
                       if stage == 1 and lesson.id in GAMBIT_NOTES else [])


COMPARISONS = CONTENT["openings"]["comparisons"]
EXTRA_EXAMPLES = frozen(CONTENT["openings"]["comparison_examples"])


def examples_for(lesson, stage):
    if stage not in READING or stage == 10:
        return []
    def example(title, line):
        board = chess.Board()
        history = []
        positions = [{"fen": board.fen(), "uci": None, "san": None, "ply": 0}]
        sans = line.split()
        if stage != 7:
            sans = sans[:8]
        for san in sans:
            move = board.parse_san(san)
            history.append({"uci": move.uci(), "san": board.san(move)})
            board.push(move)
            positions.append({"fen": board.fen(), "uci": move.uci(), "san": san, "ply": len(history)})
        return {"title": title, "fen": board.fen(), "history": history, "positions": positions}
    examples = [example(lesson.title, lesson.lines[0])]
    if stage == 1:
        other = COMPARISONS[lesson.id]
        title, line = EXTRA_EXAMPLES[other] if other in EXTRA_EXAMPLES else (BY_ID[other].title, BY_ID[other].lines[0])
        examples.append(example(title, line))
    return examples


def view(lesson, stage, state, all_state, feedback="", wrong=False, pending=False):
    options = units(lesson, stage)
    unit = options[min(state["unit"], len(options)-1)] if options else None
    examples = examples_for(lesson, stage)
    path = state["path"] + ([state["pending"]] if state.get("pending") else [])
    if examples:
        path = [m["uci"] for m in examples[0]["history"]]
    board = board_at(path)
    expected = None
    coach = feedback
    if stage in READING:
        coach = DETAILS[lesson.id][1]
    elif unit and not state["done"]:
        expected = unit["line"][len(state["path"])] if len(state["path"]) < len(unit["line"]) else None
        before = board_at(state["path"])
        if expected:
            detail = move_description(before, chess.Move.from_uci(expected))
            if not coach:
                coach = "Look at the pawn structure and the opponent's last move." if stage not in GUIDED else ""
                if stage == 6:
                    coach += " " + DETAILS[lesson.id][1]
                if stage in (6, 8) and state["path"]:
                    previous = board_at(state["path"][:-1])
                    last = chess.Move.from_uci(state["path"][-1])
                    coach += " " + move_description(previous, last)
            if stage in GUIDED:
                coach = (coach + " Next, play " + before.san(chess.Move.from_uci(expected)) + ". " + detail).strip()
    if stage in (4, 5, 6, 8) and unit:
        for title, line, explanation in LINE_NOTES.get(lesson.id, ()) + BRANCHES.get(lesson.id, ()) + TACTICAL_BRANCHES.get(lesson.id, ()):
            if unit["line"] == moves_for(line):
                coach = title + ": " + explanation + " " + coach
                break
    if stage == 9 and not coach:
        coach = "Play the opening against a rating-matched opponent. You can undo and retry any move."
    replay = chess.Board()
    history = []
    for uci in path:
        move = chess.Move.from_uci(uci)
        history.append({"uci": uci, "san": replay.san(move)})
        replay.push(move)
    from ml.curriculum.study_layout import navigation, display_stages, active_stages
    return {**navigation("opening", lesson.id), "stage": stage, "stages": display_stages("opening", lesson.id, stages_for(lesson)), "completed": [int(k) for k,v in all_state["stages"].items() if v.get("done") and int(k) in active_stages("opening", lesson.id, len(stages_for(lesson)))] ,
            "unit": state["unit"], "unit_count": len(options), "done": state["done"],
            "attempts": state["attempts"], "correct": state["correct"], "fen": board.fen(),
            "history": history, "examples": examples, "coach": coach, "reading": reading(lesson, stage),
            "hint": chess.Board(board_at(state["path"]).fen()).san(chess.Move.from_uci(expected)) if expected and stage in (2,3,4,5,6) else None,
            "pending": bool(state.get("pending")), "live_coach": bool(state.get("coach_input")), "wrong": wrong,
            "videos": playlist(lesson.id) if stage == 10 else []}


def completion_event(db, lesson, mode):
    key = f"opening:{lesson.id}:{mode}"
    if not db.scalar(select(Activity.id).where(Activity.event_key == key)):
        db.add(Activity(event_key=key, kind=f"opening_{mode}_completed", count=1,
                        details={"lesson": lesson.id, "mode": mode}))


def finish_stage(db, lesson, stage, state):
    state["done"] = True
    if stage == 8:
        completion_event(db, lesson, "challenge")


def explain_error(lesson, board, move, best, state=None):
    played = board.san(move)
    alternative = board.san(best)
    fallback = ("You played " + played + ". " + move_description(board, move) +
                " Consider " + move_description(board, best) + " " + DETAILS[lesson.id][1])
    # Give the coach concrete board facts and a legal reply to the played move.
    reply = ""
    try:
        after = board.copy()
        after.push(move)
        if not after.is_game_over():
            with chess.engine.SimpleEngine.popen_uci(os.environ.get("STOCKFISH_PATH", "/usr/games/stockfish"), timeout=12) as sf:
                sf.configure({"Threads": 1, "Hash": 32})
                line = sf.analyse(after, chess.engine.Limit(time=.25, depth=14)).get("pv", [])
            if line:
                reply = after.san(line[0])
                fallback += " The opponent can reply " + reply + "."
    except (OSError, TimeoutError, chess.engine.EngineError):
        pass
    data = {"position": board.fen(), "move_delta": board_tactics.move_delta(board, move, include_replies=False), "played": played, "played_facts": move_description(board, move),
            "alternative": alternative, "alternative_facts": move_description(board, best),
            "reply_to_played": reply, "opening_plan": DETAILS[lesson.id][1]}
    if state is not None:
        state["coach_input"] = data
        return "Coach is preparing an explanation."
    return fallback


def reached_middlegame(board, ply):
    if board.is_game_over() or ply >= 14:
        return True
    if ply < 10:
        return False
    homes = {chess.B1, chess.C1, chess.F1, chess.G1, chess.B8, chess.C8, chess.F8, chess.G8}
    developed = []
    for colour, king_squares in ((chess.WHITE, (chess.C1, chess.G1)),
                                 (chess.BLACK, (chess.C8, chess.G8))):
        king = board.king(colour)
        minors = board.pieces(chess.KNIGHT, colour) | board.pieces(chess.BISHOP, colour)
        developed.append(king in king_squares and len(set(minors) - homes) >= 3)
    return all(developed)


def final_move(lesson, state, uci, elo):
    board = board_at(state["path"])
    move = chess.Move.from_uci(uci)
    side = lesson.colour == "white"
    if board.turn != side or move not in board.legal_moves:
        raise CoachError(422, "Choose a legal move for your side")
    main = moves_for(lesson.lines[0])
    ply = len(state["path"])
    expected = main[ply] if ply < len(main) else None
    bad = False
    opening_plies = IDENTITY_PLIES[lesson.id]
    if ply < opening_plies and expected and uci != expected:
        bad = True
        best = chess.Move.from_uci(expected)
    elif expected == uci and state["path"] == main[:ply]:
        best = move
    else:
        try:
            with chess.engine.SimpleEngine.popen_uci(os.environ.get("STOCKFISH_PATH", "/usr/games/stockfish"), timeout=12) as sf:
                sf.configure({"Threads": 1, "Hash": 32})
                limit = chess.engine.Limit(time=.35, depth=16)
                top = sf.analyse(board, limit)
                played = sf.analyse(board, limit, root_moves=[move])
            best = top["pv"][0]
            loss = top["score"].pov(side).score(mate_score=10000) - played["score"].pov(side).score(mate_score=10000)
            bad = loss > 80
        except (OSError, TimeoutError, chess.engine.EngineError, KeyError, IndexError, TypeError) as exc:
            raise CoachError(503, "Stockfish could not check this move") from exc
    if bad:
        state["pending"] = uci
        return explain_error(lesson, board, move, best, state)
    path = state["path"] + [uci]
    after = board_at(path)
    if not reached_middlegame(after, len(path)):
        if len(path) < opening_plies and len(path) < len(main) and path == main[:len(path)]:
            reply = main[len(path)]
        else:
            predictions = maia.predict(after.fen(), elo, elo, count=1, sample=True)["moves"]
            if not predictions:
                raise CoachError(503, "Maia did not return a legal reply")
            reply = predictions[0]["uci"]
        after.push_uci(reply)
        path.append(reply)
    state["path"] = path
    state["pending"] = None
    state["done"] = reached_middlegame(after, len(path))
    return move_description(board, move) + " " + DETAILS[lesson.id][1]


def session(db, lesson_id, action, stage=None, move=None):
    lesson = BY_ID.get(lesson_id)
    if not lesson:
        raise CoachError(404, "Opening lesson not found")
    row = progress_row(db, lesson_id)
    data = {"stage": row.details.get("stage", 0), "stages": dict(row.details.get("stages", {}))}
    from ml.curriculum.study_layout import next_stage, active_stages
    stages = stages_for(lesson)
    at = data["stage"] if stage is None else stage
    if 0 <= at < len(stages): at = next_stage("opening", lesson.id, at, len(stages))
    if not 0 <= at < len(stages):
        raise CoachError(422, "Invalid stage")
    states = data["stages"]
    state = dict(states.get(str(at), stage_state(lesson, at)))
    feedback, wrong = "", False
    if action == "reset":
        state = stage_state(lesson, at)
    elif action == "undo":
        if at != 9:
            raise CoachError(422, "Undo is available in the final game")
        if state.get("pending"):
            state.pop("pending", None)
            state.pop("coach_input", None)
        else:
            path = list(state["path"])
            minimum = 0 if lesson.colour == "white" else 1
            if len(path) > minimum:
                path.pop()
                while len(path) > minimum and board_at(path).turn != (lesson.colour == "white"):
                    path.pop()
            state.update(path=path, done=False)
    elif action in ("next", "finish_study"):
        if action == "finish_study":
            if at not in (2, 4):
                raise CoachError(422, "No guided study to finish")
            finish_stage(db, lesson, at, state)
        if at in READING:
            finish_stage(db, lesson, at, state)
        if not state["done"]:
            raise CoachError(422, "Complete this stage first")
        states[str(at)] = state
        at = next_stage("opening", lesson.id, at+1, len(stages))
        state = dict(states.get(str(at), stage_state(lesson, at)))
    elif action == "move":
        if at in READING or state["done"] or not move or state.get("pending"):
            raise CoachError(422, "No move is expected")
        board = board_at(state["path"])
        chosen = chess.Move.from_uci(move)
        if chosen not in board.legal_moves or board.turn != (lesson.colour == "white"):
            raise CoachError(422, "Choose a legal move for your side")
        state["attempts"] += 1
        if at == 9:
            feedback = final_move(lesson, state, move, max(600, min(2600, current_rating(db))))
            wrong = bool(state.get("pending"))
            if not wrong:
                state["correct"] += 1
            if state["done"]:
                finish_stage(db, lesson, at, state)
        else:
            options = units(lesson, at)
            unit = options[state["unit"]]
            expected = unit["line"][len(state["path"])]
            if move != expected:
                wrong = True
                feedback = move_description(board, chosen) + " This leaves the planned line. "
                if at != 8:
                    feedback += "Consider " + move_description(board, chess.Move.from_uci(expected)) + " " + DETAILS[lesson.id][1]
            else:
                state["correct"] += 1
                feedback = move_description(board, chosen) + " " + DETAILS[lesson.id][1]
                path = list(state["path"]) + [move]
                path = auto_reply(path, unit["line"], lesson.colour == "white")
                if unit.get("single") or len(path) >= len(unit["line"]):
                    state["unit"] += 1
                    if state["unit"] >= len(options):
                        state["unit"] = len(options)-1
                        state["path"] = path
                        finish_stage(db, lesson, at, state)
                    else:
                        nxt = options[state["unit"]]
                        state["path"] = auto_reply(initial_unit(nxt), nxt["line"], lesson.colour == "white")
                else:
                    state["path"] = path
    elif action != "open":
        raise CoachError(422, "Unknown action")
    if state["done"] and action == "move" and not wrong:
        feedback += " Stage complete."
    if action == "move":
        state["feedback"], state["wrong"] = feedback, wrong
    elif action == "undo":
        state.pop("feedback", None)
        state.pop("wrong", None)
    states[str(at)] = state
    if all(states.get(str(i), {}).get("done") for i in active_stages("opening", lesson.id, len(stages))):
        completion_event(db, lesson, "lesson")
    if action == "open":
        feedback, wrong = state.get("feedback", ""), state.get("wrong", False)
    data.update(stage=at, stages=states)
    row.details = data
    db.commit()
    result = view(lesson, at, state, data, feedback, wrong)
    if at in (2, 3, 4, 5, 6) and not state["done"]:
        from ml.curriculum import verify
        options = units(lesson, at)
        if options:
            line = options[min(state["unit"], len(options)-1)]["line"]
            path = state["path"]
            if len(path) < len(line):
                result["coach"] += verify.advice(db, "opening", lesson.id, board_at(path),
                                                  chess.Move.from_uci(line[len(path)]))
    return result

def stream_error(db, lesson_id):
    from ml.coaching import llm
    row = db.scalar(select(Activity).where(Activity.event_key == "course:" + lesson_id))
    if not row:
        raise CoachError(404, "Opening session not found")
    state = row.details.get("stages", {}).get("9", {})
    data = state.get("coach_input")
    if not data or not state.get("pending"):
        raise CoachError(404, "No opening explanation is pending")
    bind = db.get_bind()
    def generate():
        chunks = []
        for chunk in coach_chain.stream("opening", data):
            if chunk is llm.STREAM_RESET:
                chunks = []
            else:
                chunks.append(chunk)
            yield chunk
        body = plain_coach_text("".join(chunks), "")
        if body:
            from sqlalchemy.orm import Session
            with Session(bind) as writer:
                saved = writer.scalar(select(Activity).where(Activity.event_key == "course:" + lesson_id).with_for_update())
                if saved:
                    details = dict(saved.details)
                    stages = dict(details.get("stages", {}))
                    current = dict(stages.get("9", {}))
                    if current.get("coach_input") == data:
                        current.pop("coach_input", None)
                        current["feedback"] = body
                        stages["9"] = current
                        details["stages"] = stages
                        saved.details = details
                        writer.commit()
    return generate()
