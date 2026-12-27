"""One-attempt notation training with server-side timing and separate ratings."""
from threading import Lock

from sqlalchemy import select, func

from app.models import Activity, utcnow
from app.notation_models import NotationAttempt
from app.study_models import RatingEvent
from ml.notation.exercises import choose, fingerprint, score, time_limit
from ml.coaching.service import CoachError

_lock = Lock()


def rating(db):
    event = db.scalar(select(RatingEvent).where(RatingEvent.kind == "notation")
                      .order_by(RatingEvent.created_at.desc(), RatingEvent.id.desc()).limit(1))
    return event.rating if event else 0


def elapsed(attempt):
    return max(0, round((utcnow() - attempt.created_at).total_seconds() * 1000))


def view(attempt):
    ex = attempt.exercise
    done = attempt.status != "active"
    return {"id": attempt.id, "kind": ex["kind"], "fen": ex["fen"], "prompt": ex["prompt"],
            "status": attempt.status, "rating": attempt.rating_after if done else attempt.rating_before,
            "rating_before": attempt.rating_before, "rating_change":
                attempt.rating_after - attempt.rating_before if done else None,
            "time_limit": attempt.time_limit, "elapsed_ms": attempt.elapsed_ms if done else elapsed(attempt),
            "repeat_count": attempt.repeat_count,
            "answer": ex["answer"] if done else None, "explanation": ex["explanation"] if done else None}


def active(db):
    return db.scalar(select(NotationAttempt).where(NotationAttempt.status == "active")
                     .order_by(NotationAttempt.id.desc()).limit(1))


def stats(db):
    counts = dict(db.execute(select(NotationAttempt.status, func.count(NotationAttempt.id))
                             .group_by(NotationAttempt.status)).all())
    current = active(db)
    return {"rating": rating(db), "completed": counts.get("correct", 0) + counts.get("wrong", 0),
            "correct": counts.get("correct", 0), "active": view(current) if current else None}


def next_attempt(db):
    with _lock:
        current = active(db)
        if current:
            return view(current)
        counts = dict(db.execute(select(NotationAttempt.fingerprint, func.count(NotationAttempt.id))
                                 .where(NotationAttempt.status != "active")
                                 .group_by(NotationAttempt.fingerprint)).all())
        current_rating = rating(db)
        ex = choose(current_rating, counts)
        key = fingerprint(ex)
        attempt = NotationAttempt(fingerprint=key, exercise=ex, status="active",
                                  rating_before=current_rating, time_limit=time_limit(current_rating),
                                  repeat_count=counts.get(key, 0))
        db.add(attempt)
        db.commit()
        return view(attempt)


def answer(db, attempt_id, response, give_up=False):
    with _lock:
        attempt = db.get(NotationAttempt, attempt_id)
        if not attempt:
            raise CoachError(404, "Notation exercise not found")
        if attempt.status != "active":
            raise CoachError(409, "This exercise has already been answered")
        if not give_up and not response:
            raise CoachError(422, "Choose a square or move")
        correct = not give_up and response == attempt.exercise["answer"]
        ms = elapsed(attempt)
        delta = score(attempt.rating_before, attempt.exercise["difficulty"], ms,
                      attempt.time_limit, correct, attempt.repeat_count)
        attempt.status = "correct" if correct else "wrong"
        attempt.elapsed_ms = ms
        attempt.rating_after = attempt.rating_before + delta
        attempt.finished_at = utcnow()
        db.add(RatingEvent(event_key=f"notation:{attempt.id}", kind="notation", rating=attempt.rating_after,
                           details={"correct": correct, "elapsed_ms": ms, "delta": delta}))
        if correct:
            db.add(Activity(event_key=f"notation:{attempt.id}", kind="notation_puzzle_solved",
                            details={"attempt_id": attempt.id}))
        db.commit()
        return view(attempt)
