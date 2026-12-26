"""Rated general puzzles. Game-review practice never writes these ratings."""
import random
import threading

import chess
from sqlalchemy import select, func

from app.models import Activity, utcnow
from app.puzzle_models import Puzzle, PuzzleAttempt
from app.study_models import RatingEvent
from ml.coaching.service import CoachError

_lock = threading.Lock()
CALIBRATION = 10


def finished(db):
    return list(db.scalars(select(PuzzleAttempt).where(PuzzleAttempt.status != "active")
                           .order_by(PuzzleAttempt.id)))


def stats(db):
    attempts = finished(db)
    themes = {}
    for attempt in attempts:
        puzzle = db.get(Puzzle, attempt.puzzle_id)
        if not puzzle: continue
        for theme in puzzle.themes:
            row = themes.setdefault(theme, {"attempts": 0, "solved": 0})
            row["attempts"] += 1
            row["solved"] += int(attempt.status == "solved")
    sources = dict(db.execute(select(Puzzle.source, func.count(Puzzle.id)).where(Puzzle.active.is_(True))
                              .group_by(Puzzle.source)).all())
    return {"sources": sources, "rating": attempts[-1].rating_after if attempts else 1200,
            "calibration_done": min(CALIBRATION, len(attempts)), "calibration_total": CALIBRATION,
            "attempts": len(attempts), "solved": sum(a.status == "solved" for a in attempts),
            "themes": themes, "available": db.scalar(select(func.count(Puzzle.id)).where(Puzzle.active.is_(True)))}


def objective(puzzle):
    themes = {str(theme).lower() for theme in (puzzle.themes or [])}
    for name, text in (("mate in one", "Find a forced checkmate in one move."),
                       ("mate in two", "Find a forced checkmate in two moves."),
                       ("mate in three", "Find a forced checkmate in three moves.")):
        if name in themes:
            return text
    if "checkmate" in themes:
        return "Find a forced checkmate sequence."
    if "material gain" in themes or "hanging piece" in themes or "capturing the defender" in themes:
        return "Find a sequence that wins material."
    if "trade" in themes or "exchange" in themes:
        return "Find a favourable trade or exchange."
    if any(theme in themes for theme in ("fork", "pin", "skewer", "discovered attack", "sacrifice")):
        return "Find a tactical sequence that creates a lasting advantage."
    return "Find a sequence that improves your position."


def board_for(puzzle, ply):
    board = chess.Board(puzzle.fen)
    last = puzzle.last_uci
    for uci in puzzle.solution[:ply]:
        board.push_uci(uci)
        last = uci
    return board, last


def view(db, attempt):
    puzzle = db.get(Puzzle, attempt.puzzle_id)
    board, last = board_for(puzzle, attempt.ply)
    history_board = chess.Board(puzzle.fen)
    history_last = puzzle.last_uci
    history = [{"fen": history_board.fen(), "last_uci": history_last}]
    for uci in puzzle.solution[:attempt.ply]:
        history_board.push_uci(uci)
        history_last = uci
        history.append({"fen": history_board.fen(), "last_uci": history_last})
    complete = attempt.status != "active"
    if attempt.off_line_uci:
        last = attempt.off_line_uci
        board.push_uci(last)
        history.append({"fen": board.fen(), "last_uci": last})
    return {"id": attempt.id, "fen": board.fen(), "last_uci": last, "status": attempt.status,
            "solver_colour": puzzle.fen.split()[1],
            "wrong_move": bool(attempt.off_line_uci and not complete),
            "ply": attempt.ply, "solver_moves": (len(puzzle.solution)+1)//2,
            "rating": attempt.rating_after if complete else attempt.rating_before,
            "rating_change": attempt.rating_after - attempt.rating_before if complete else None,
            "calibration": attempt.calibration, "hint_used": attempt.hint_used,
            "themes": puzzle.themes if complete else [],
            "solution": puzzle.solution if complete else [], "start_fen": puzzle.fen if complete else None,
            "history": history, "goal": objective(puzzle), "puzzle_rating": puzzle.rating, "source": puzzle.source,
            "source_id": puzzle.source_id if complete else None, "game_url": puzzle.game_url if complete else None}


def next_puzzle(db):
    with _lock:
        active = db.scalar(select(PuzzleAttempt).where(PuzzleAttempt.status == "active").order_by(PuzzleAttempt.id.desc()))
        if active: return view(db, active)
        history = finished(db)
        rating = history[-1].rating_after if history else 1200
        calibration = len(history) < CALIBRATION
        offsets = (-300, 200, 0, -150, 300, -250, 150, 0, -100, 100)
        target = max(600, min(2600, rating + (offsets[len(history)] if calibration else 0)))
        puzzles = list(db.scalars(select(Puzzle).where(Puzzle.active.is_(True))))
        if not puzzles: raise CoachError(503, "The general puzzle bank has not been generated yet.")
        seen = {a.puzzle_id for a in history}
        pool = [p for p in puzzles if p.id not in seen]
        if not pool:
            # Repeat the least recently seen positions when the bank is exhausted.
            recent = {a.puzzle_id: a.id for a in history}
            pool = sorted(puzzles, key=lambda p: recent.get(p.id, 0))[:max(1, len(puzzles)//5)]
        pool.sort(key=lambda p: abs(p.rating-target))
        puzzle = random.SystemRandom().choice(pool[:min(5, len(pool))])
        attempt = PuzzleAttempt(puzzle_id=puzzle.id, rating_before=rating, calibration=calibration)
        db.add(attempt)
        db.commit()
        return view(db, attempt)


def finish(db, attempt, puzzle, solved):
    attempt.status = "solved" if solved else "failed"
    expected = 1 / (1 + 10 ** ((puzzle.rating - attempt.rating_before) / 400))
    k = 100 if attempt.calibration else 32
    clean_gain = round(k * (1 - expected))
    if not solved:
        penalty_tier = 3
    elif attempt.hint_used:
        penalty_tier = 2 if attempt.wrong_after_hint else 1
    else:
        penalty_tier = 0
    if penalty_tier:
        # Keep the tiers distinct even when the clean reward rounds to very few points.
        delta = -max(penalty_tier, round(clean_gain * penalty_tier / 5))
    else:
        delta = 0 if attempt.had_wrong_move else clean_gain
    attempt.rating_after = max(600, min(2600, attempt.rating_before + delta))
    attempt.finished_at = utcnow()
    db.add(RatingEvent(event_key=f"general-puzzle:{attempt.id}", kind="general_puzzle",
                       rating=attempt.rating_after, details={"puzzle_id": puzzle.id, "solved": solved}))
    db.add(Activity(event_key=f"general-puzzle:{attempt.id}", kind="general_puzzle_solved" if solved else "general_puzzle_failed",
                    count=1, details={"puzzle_id": puzzle.id, "themes": puzzle.themes}))


def answer(db, attempt_id, uci=None, give_up=False, retry=False):
    with _lock:
        attempt = db.get(PuzzleAttempt, attempt_id)
        if not attempt: raise CoachError(404, "Puzzle attempt not found")
        if attempt.status != "active": return view(db, attempt)
        puzzle = db.get(Puzzle, attempt.puzzle_id)
        before_reply = None
        if give_up:
            attempt.off_line_uci = None
            finish(db, attempt, puzzle, False)
        elif retry:
            attempt.off_line_uci = None
        else:
            if attempt.off_line_uci:
                raise CoachError(409, "Undo the wrong move before trying again")
            board, _ = board_for(puzzle, attempt.ply)
            try: move = chess.Move.from_uci(uci or "")
            except ValueError as exc: raise CoachError(422, "Invalid move") from exc
            if move not in board.legal_moves: raise CoachError(422, "Choose a legal move")
            board.push(move)
            if move.uci() != puzzle.solution[attempt.ply]:
                attempt.off_line_uci = move.uci()
                if board.is_checkmate():
                    finish(db, attempt, puzzle, True)
                else:
                    attempt.had_wrong_move = True
                    attempt.wrong_after_hint = attempt.wrong_after_hint or attempt.hint_used
            else:
                attempt.ply += 1
                if attempt.ply < len(puzzle.solution):
                    before_reply = {"fen": board.fen(), "last_uci": move.uci()}
                    attempt.ply += 1
                if attempt.ply >= len(puzzle.solution):
                    finish(db, attempt, puzzle, True)
        db.commit()
        return {**view(db, attempt), "before_reply": before_reply}


def hint(db, attempt_id):
    with _lock:
        attempt = db.get(PuzzleAttempt, attempt_id)
        if not attempt: raise CoachError(404, "Puzzle attempt not found")
        if attempt.status != "active": raise CoachError(409, "This puzzle is already complete")
        if attempt.off_line_uci: raise CoachError(409, "Undo the wrong move before asking for a hint")
        puzzle = db.get(Puzzle, attempt.puzzle_id)
        if attempt.ply >= len(puzzle.solution): raise CoachError(409, "No move remains to hint")
        attempt.hint_used = True
        db.commit()
        move = chess.Move.from_uci(puzzle.solution[attempt.ply])
        return {"square": chess.square_name(move.from_square), "hint_used": True}
