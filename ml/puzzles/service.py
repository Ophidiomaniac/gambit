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
    sources = dict(db.execute(select(Puzzle.source, func.count(Puzzle.id)).group_by(Puzzle.source)).all())
    return {"sources": sources, "rating": attempts[-1].rating_after if attempts else 1200,
            "calibration_done": min(CALIBRATION, len(attempts)), "calibration_total": CALIBRATION,
            "attempts": len(attempts), "solved": sum(a.status == "solved" for a in attempts),
            "themes": themes, "available": len(list(db.scalars(select(Puzzle.id))))}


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
    complete = attempt.status != "active"
    return {"id": attempt.id, "fen": board.fen(), "last_uci": last, "status": attempt.status,
            "ply": attempt.ply, "solver_moves": (len(puzzle.solution)+1)//2,
            "rating": attempt.rating_after if complete else attempt.rating_before,
            "rating_change": attempt.rating_after - attempt.rating_before if complete else None,
            "calibration": attempt.calibration, "hint_used": attempt.hint_used,
            "themes": puzzle.themes if complete else [],
            "solution": puzzle.solution if complete else [], "start_fen": puzzle.fen if complete else None,
            "puzzle_rating": puzzle.rating if complete else None, "source": puzzle.source,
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
        puzzles = list(db.scalars(select(Puzzle)))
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


def finish(db, attempt, puzzle, solved, penalty=0):
    attempt.status = "solved" if solved else "failed"
    expected = 1 / (1 + 10 ** ((puzzle.rating - attempt.rating_before) / 400))
    k = 100 if attempt.calibration else 32
    hint_penalty = 3 if attempt.hint_used and solved else 0
    attempt.rating_after = max(600, min(2600, round(attempt.rating_before + k*(int(solved)-expected) - hint_penalty - penalty)))
    attempt.finished_at = utcnow()
    db.add(RatingEvent(event_key=f"general-puzzle:{attempt.id}", kind="general_puzzle",
                       rating=attempt.rating_after, details={"puzzle_id": puzzle.id, "solved": solved}))
    db.add(Activity(event_key=f"general-puzzle:{attempt.id}", kind="general_puzzle_solved" if solved else "general_puzzle_failed",
                    count=1, details={"puzzle_id": puzzle.id, "themes": puzzle.themes}))


def answer(db, attempt_id, uci=None, give_up=False):
    with _lock:
        attempt = db.get(PuzzleAttempt, attempt_id)
        if not attempt: raise CoachError(404, "Puzzle attempt not found")
        if attempt.status != "active": return view(db, attempt)
        puzzle = db.get(Puzzle, attempt.puzzle_id)
        board, _ = board_for(puzzle, attempt.ply)
        if give_up:
            finish(db, attempt, puzzle, False, penalty=24)
        else:
            try: move = chess.Move.from_uci(uci or "")
            except ValueError as exc: raise CoachError(422, "Invalid move") from exc
            if move not in board.legal_moves: raise CoachError(422, "Choose a legal move")
            if move.uci() != puzzle.solution[attempt.ply]:
                finish(db, attempt, puzzle, False)
            else:
                after_move = board.copy(stack=False)
                after_move.push(move)
                if after_move.is_checkmate():
                    finish(db, attempt, puzzle, True)
                    db.commit()
                    return view(db, attempt)
                attempt.ply += 1
                if attempt.ply < len(puzzle.solution):
                    attempt.ply += 1  # Replay the opponent's verified reply.
                if attempt.ply >= len(puzzle.solution):
                    finish(db, attempt, puzzle, True)
        db.commit()
        return view(db, attempt)


def hint(db, attempt_id):
    with _lock:
        attempt = db.get(PuzzleAttempt, attempt_id)
        if not attempt: raise CoachError(404, "Puzzle attempt not found")
        if attempt.status != "active": raise CoachError(409, "This puzzle is already complete")
        puzzle = db.get(Puzzle, attempt.puzzle_id)
        if attempt.ply >= len(puzzle.solution): raise CoachError(409, "No move remains to hint")
        attempt.hint_used = True
        db.commit()
        move = chess.Move.from_uci(puzzle.solution[attempt.ply])
        return {"square": chess.square_name(move.from_square), "hint_used": True}
