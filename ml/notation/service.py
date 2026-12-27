"""One chance per presentation, with retirement after four successful solves."""
import random
from threading import Lock

import chess
from sqlalchemy import select, func

from app.models import Activity, utcnow
from app.notation_models import NotationAttempt
from app.study_models import RatingEvent
from ml.notation.builder import build, pool_key, white_seed
from ml.notation.exercises import score, time_limit, density_target, density_weight
from ml.coaching.service import CoachError

_lock = Lock()
MAX_SOLVES = 4
ANIMATION_CREDIT_MS = 600


def rating(db):
    event = db.scalar(select(RatingEvent).where(RatingEvent.kind == "notation")
                      .order_by(RatingEvent.created_at.desc(), RatingEvent.id.desc()).limit(1))
    return event.rating if event else 0


def elapsed(attempt):
    return max(0, round((utcnow() - attempt.created_at).total_seconds() * 1000) - (attempt.ply // 2) * ANIMATION_CREDIT_MS)


def moves_for(ex):
    if "moves" in ex: return ex["moves"]
    return [] if ex["kind"] == "square" else [ex["answer"]]


def view(attempt):
    ex = attempt.exercise
    done = attempt.status != "active"
    moves = moves_for(ex)
    board = chess.Board(ex["fen"])
    last = None
    for uci in moves[:attempt.ply]:
        board.push_uci(uci)
        last = uci
    return {"id": attempt.id, "kind": ex["kind"], "fen": board.fen(), "initial_fen": ex["fen"],
            "prompt": " ".join(ex["sans"][::2]) if ex["kind"] == "sequence" else ex["prompt"],
            "sans": ex.get("sans", [ex["prompt"]])[::2], "ply": attempt.ply,
            "last_uci": last, "status": attempt.status, "rating": attempt.rating_after if done else attempt.rating_before,
            "rating_before": attempt.rating_before, "rating_change":
                attempt.rating_after - attempt.rating_before if done else None,
            "time_limit": attempt.time_limit, "elapsed_ms": attempt.elapsed_ms if done else elapsed(attempt),
            "repeat_count": attempt.repeat_count, "max_solves": MAX_SOLVES, "solves_after": attempt.repeat_count + int(attempt.status == "correct"),
            "answer": ex["answer"] if done else None, "explanation": ex["explanation"] if done else None,
            "engine_selected": ex.get("engine_selected", False)}


def active(db):
    attempt = db.scalar(select(NotationAttempt).where(NotationAttempt.status == "active", NotationAttempt.repeat_count < MAX_SOLVES)
                        .order_by(NotationAttempt.id.desc()).limit(1))
    if attempt and attempt.exercise["kind"] != "square":
        normalized = white_seed(attempt.exercise)
        if normalized is not attempt.exercise:
            attempt.exercise = normalized
            attempt.pool_key = attempt.fingerprint = pool_key(normalized)
            db.commit()
    return attempt


def stats(db):
    counts = dict(db.execute(select(NotationAttempt.status, func.count(NotationAttempt.id))
                             .group_by(NotationAttempt.status)).all())
    current = active(db)
    from ml.notation.progress import inventory
    return {"inventory": inventory(db), "rating": rating(db), "completed": counts.get("correct", 0) + counts.get("wrong", 0),
            "correct": counts.get("correct", 0), "active": view(current) if current else None}


def select_exercise(db, current_rating, rng):
    successes = dict(db.execute(select(NotationAttempt.pool_key, func.count(NotationAttempt.id))
        .where(NotationAttempt.status == "correct").group_by(NotationAttempt.pool_key)).all())
    # Reuse previously presented positions, including failed ones. A failed attempt
    # does not advance the retirement counter.
    previous = {}
    rows = db.scalars(select(NotationAttempt).where(NotationAttempt.status != "active")
                      .order_by(NotationAttempt.id.desc())).all()
    last_key = rows[0].pool_key if rows else None
    for row in rows:
        if successes.get(row.pool_key, 0) < MAX_SOLVES:
            previous.setdefault(row.pool_key, row.exercise)
    target, spread = density_target(current_rating)
    def pieces(ex):
        return sum(c.isalpha() for c in ex["fen"].split()[0])
    repeatable = [ex for key, ex in previous.items() if key != last_key and
                  abs(pieces(ex) - target) <= max(3, 2.5 * spread) and
                  (ex["kind"] == "square" or ex.get("engine_selected") or
                   (current_rating < 500 and pieces(ex) <= 5))]
    if repeatable and rng.random() < .4:
        weights = [density_weight(pieces(ex), current_rating) for ex in repeatable]
        ex = rng.choices(repeatable, weights=weights, k=1)[0]
        return ex, pool_key(ex), successes.get(pool_key(ex), 0)
    for _ in range(80):
        try:
            ex = build(current_rating, rng)
        except ValueError:
            continue
        key = pool_key(ex)
        if successes.get(key, 0) < MAX_SOLVES and key != last_key:
            return ex, key, successes.get(key, 0)
    if repeatable:
        ex = rng.choice(repeatable)
        return ex, pool_key(ex), successes.get(pool_key(ex), 0)
    raise CoachError(503, "No notation positions are available right now")


def next_attempt(db):
    with _lock:
        current = active(db)
        if current:
            return view(current)
        current_rating = rating(db)
        ex, key, successes = select_exercise(db, current_rating, random.SystemRandom())
        normalized = white_seed(ex)
        if normalized is not ex:
            ex, key = normalized, pool_key(normalized)
        moves = moves_for(ex)
        limit = time_limit(current_rating)
        if limit is not None:
            limit *= max(1, (len(moves) + 1) // 2)
        attempt = NotationAttempt(fingerprint=key, pool_key=key, exercise=ex, status="active", ply=0,
                                  rating_before=current_rating, time_limit=limit, repeat_count=successes)
        db.add(attempt)
        db.commit()
        return view(attempt)


def finish(db, attempt, correct):
    ms = elapsed(attempt)
    learner_moves = max(1, (len(moves_for(attempt.exercise)) + 1) // 2)
    delta = score(attempt.rating_before, attempt.exercise["difficulty"], ms,
                  attempt.time_limit, correct, attempt.repeat_count, learner_moves)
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


def answer(db, attempt_id, response, give_up=False):
    with _lock:
        attempt = db.get(NotationAttempt, attempt_id)
        if not attempt:
            raise CoachError(404, "Notation exercise not found")
        if attempt.status != "active" or attempt.repeat_count >= MAX_SOLVES:
            raise CoachError(409, "This presentation is no longer available")
        if not give_up and not response:
            raise CoachError(422, "Choose a square or move")
        ex = attempt.exercise
        moves = moves_for(ex)
        expected = moves[attempt.ply] if moves else ex["answer"]
        if not give_up:
            if ex["kind"] == "square":
                try:
                    chess.parse_square(response)
                except (ValueError, TypeError):
                    raise CoachError(422, "Choose a valid square")
            else:
                board = chess.Board(ex["fen"])
                for uci in moves[:attempt.ply]:
                    board.push_uci(uci)
                try:
                    move = chess.Move.from_uci(response)
                except (ValueError, TypeError):
                    raise CoachError(422, "Choose a legal move for White")
                if board.turn != chess.WHITE or move not in board.legal_moves:
                    raise CoachError(422, "Choose a legal move for White")
        if give_up or response != expected:
            finish(db, attempt, False)
            return {**view(attempt), "updates": []}
        updates = []
        if moves:
            board = chess.Board(ex["fen"])
            for uci in moves[:attempt.ply]:
                board.push_uci(uci)
            # Apply the learner's move and the automatic opponent reply.
            for uci in moves[attempt.ply:attempt.ply + 2]:
                move = chess.Move.from_uci(uci)
                san = board.san(move)
                board.push(move)
                updates.append({"fen": board.fen(), "uci": uci, "san": san})
            attempt.ply += len(updates)
        if not moves or attempt.ply >= len(moves):
            finish(db, attempt, True)
        else:
            db.commit()
        return {**view(attempt), "updates": updates}
