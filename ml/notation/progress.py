"""Distinct notation positions and mastery progress."""
from functools import lru_cache

from sqlalchemy import select, func

from app.notation_models import NotationAttempt
from ml.notation.builder import pool_key
from ml.notation.exercises import bank
from ml.notation.service import MAX_SOLVES


@lru_cache(maxsize=1)
def available_keys():
    return frozenset(pool_key(ex) for exercises in bank().values() for ex in exercises)


def inventory(db):
    rows = db.execute(select(NotationAttempt.pool_key, NotationAttempt.status, func.count(NotationAttempt.id))
                      .where(NotationAttempt.status != "active")
                      .group_by(NotationAttempt.pool_key, NotationAttempt.status)).all()
    seen, solved = set(), {}
    for key, status, count in rows:
        seen.add(key)
        if status == "correct":
            solved[key] = count
    total = len(available_keys() | seen)
    mastered = sum(count >= MAX_SOLVES for count in solved.values())
    return {"total": total, "seen": len(seen), "solved": len(solved),
            "mastered": mastered, "max_solves": MAX_SOLVES, "available": max(0, total - mastered)}
