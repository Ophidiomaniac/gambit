"""Count completed stages once per current course."""
from sqlalchemy import select
from app.models import Activity
from ml.curriculum.progress import upgrade
from ml.openings.course import BY_ID as OPENINGS
from ml.openings.extra import GAMBIT_PARENTS
from ml.endgames.course import BY_ID as ENDGAMES
from ml.learning.catalog import LESSONS, CATEGORIES


def stage_progress(db):
    groups = {
        "opening_lessons": ("course_progress", "course:", set(OPENINGS) - set(GAMBIT_PARENTS), 10),
        "endgame_lessons": ("endgame_progress", "endgame-course:", set(ENDGAMES), 9),
    }
    groups.update({c + "_lessons": ("learning_progress", "learning:",
        {l.id for l in LESSONS if l.category == c}, 9) for c in CATEGORIES})
    rows = list(db.scalars(select(Activity).where(Activity.kind.in_(
        ("course_progress", "endgame_progress", "learning_progress")))))
    result = {}
    for name, (kind, prefix, ids, stage_count) in groups.items():
        completed = {}
        for row in rows:
            if row.kind != kind or not row.event_key.startswith(prefix):
                continue
            ident = row.event_key.removeprefix(prefix)
            if ident not in ids:
                continue
            data = row.details or {}
            if kind != "course_progress":
                data = upgrade(data, endgame=kind == "endgame_progress")
            completed[ident] = sum(1 for k, state in data.get("stages", {}).items()
                                   if k.isdigit() and 0 <= int(k) < stage_count and state.get("done"))
        result[name] = {"done": sum(completed.values()), "total": len(ids) * stage_count}
    gambits = result["gambits_lessons"]
    gambits["total"] += 10 * len(GAMBIT_PARENTS)
    for row in rows:
        if row.kind == "course_progress" and row.event_key.removeprefix("course:") in GAMBIT_PARENTS:
            gambits["done"] += sum(1 for k, state in (row.details or {}).get("stages", {}).items()
                                   if k.isdigit() and 0 <= int(k) < 10 and state.get("done"))
    return result
