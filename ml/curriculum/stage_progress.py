"""Count completed stages once per current course."""
from sqlalchemy import select
from app.models import Activity
from ml.curriculum.progress import upgrade
from ml.openings.course import BY_ID as OPENINGS
from ml.openings.videos import VIDEOS as OPENING_VIDEOS
from ml.openings.extra import GAMBIT_PARENTS
from ml.endgames.course import BY_ID as ENDGAMES
from ml.learning.catalog import LESSONS, CATEGORIES


def stage_progress(db):
    from ml.curriculum.study_layout import active_stages
    from ml.learning.exchange_workshop import STAGES as WORKSHOP_STAGES, upgrade_workshop
    from ml.learning.calculation_masterclass import STAGES as CALCULATION_STAGES
    from ml.learning.self_analysis import STAGES as SELF_ANALYSIS_STAGES
    totals = {"exchange-workshop": len(WORKSHOP_STAGES), "strong-moves-masterclass": len(CALCULATION_STAGES),
              "self-analysis-masterclass": len(SELF_ANALYSIS_STAGES)}
    opening_totals = {ident: 10 + int(bool(OPENING_VIDEOS.get(ident))) for ident in OPENINGS}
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
        def visible(ident):
            limit = totals.get(ident, opening_totals.get(ident, stage_count))
            study_kind = "opening" if kind == "course_progress" else "endgame" if kind == "endgame_progress" else "concept"
            return active_stages(study_kind, ident, limit)
        completed = {}
        for row in rows:
            if row.kind != kind or not row.event_key.startswith(prefix):
                continue
            ident = row.event_key.removeprefix(prefix)
            if ident not in ids:
                continue
            data = row.details or {}
            if kind != "course_progress":
                data = upgrade_workshop(data) if ident == "exchange-workshop" else upgrade(data, endgame=kind == "endgame_progress")
            limit = totals.get(ident, opening_totals.get(ident, stage_count))
            completed[ident] = sum(1 for k, state in data.get("stages", {}).items()
                                   if k.isdigit() and int(k) in visible(ident) and state.get("done"))
        result[name] = {"done": sum(completed.values()), "total": sum(len(visible(i)) for i in ids)}
    gambits = result["gambits_lessons"]
    gambits["total"] += sum(len(active_stages("opening", i, opening_totals[i])) for i in GAMBIT_PARENTS)
    for row in rows:
        if row.kind == "course_progress" and row.event_key.removeprefix("course:") in GAMBIT_PARENTS:
            gambits["done"] += sum(1 for k, state in (row.details or {}).get("stages", {}).items()
                                   if k.isdigit() and int(k) in active_stages("opening", row.event_key.removeprefix("course:"), opening_totals[row.event_key.removeprefix("course:")]) and state.get("done"))
    pattern_rows = list(db.scalars(select(Activity).where(Activity.kind == "pattern_progress")))
    from ml.patterns.catalog import PATTERNS, PINNED_IDS
    result["patterns_lessons"] = {"done": sum(len(set(r.details.get("completed", []))) for r in pattern_rows),
                                  "total": len(PATTERNS) * 10 + len(PINNED_IDS) * 6}
    return result
