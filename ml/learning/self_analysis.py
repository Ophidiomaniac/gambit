"""Independent position assessment with notes saved before reference reveal."""
from threading import Lock

from sqlalchemy import select

from app.models import Activity
from ml.coaching.service import CoachError
from ml.curriculum.progress import upgrade
from ml.learning.exchange_annotations import describe_line, read_position, step
from ml.learning.exchange_workshop import positions
from ml.learning.self_analysis_data import MODULES
from ml.learning.self_analysis_lines import LINES
from ml.learning.self_analysis_notes import COMPARISONS
from ml.learning.self_analysis_theory import THEORY

LESSON_ID = "self-analysis-masterclass"
WORKED_START = len(MODULES)
CHALLENGE_START = WORKED_START + sum(len(cases) - 1 for _, cases in MODULES)
STAGES = (
    tuple("Theory · " + name for name, _ in MODULES)
    + tuple("Worked example · " + case[0] for _, cases in MODULES for case in cases[:-1])
    + tuple("Reflection · " + cases[-1][0] for _, cases in MODULES)
)
LABELS = {"white_better": "White better", "white_slightly": "White slightly better",
          "equal": "Roughly equal", "black_slightly": "Black slightly better", "black_better": "Black better"}
_lock = Lock()


def stage_case(at):
    if at < WORKED_START:
        group, mode, index = at, "theory", 0
    elif at < CHALLENGE_START:
        group, index = divmod(at - WORKED_START, 2)
        mode = "worked"
    else:
        group, mode, index = at - CHALLENGE_START, "challenge", 2
    return group, mode, MODULES[group][1][index]


def study_lines(case):
    fen, _, main, alternative = LINES[case[0]]
    return positions(fen, main), positions(fen, alternative)


def reading_steps(group, mode, case, main, alternative):
    from ml.curriculum.screened import line_review
    if mode == "theory":
        return [step(title, body, main[:1]) for title, body in THEORY[group]]
    title, _, note, question = case
    reference = LABELS[LINES[title][1]]
    main_note, alternative_note = COMPARISONS[title]
    return [
        step("Position features", note + " " + read_position(main, question, group), main[:1]),
        step("Reference assessment", "The reference assessment is " + reference.lower() +
             ". This is a guide to compare with your own judgment. " + main_note + " " + describe_line(main) + line_review("concept", "self-analysis-masterclass", main), main),
        step("Compare another line", alternative_note + " " +
             describe_line(alternative) + line_review("concept", "self-analysis-masterclass", alternative), alternative),
        step("Write the takeaway", THEORY[group][-1][1], main[:1]),
    ]


def session(db, action, stage=None, reflection=None):
    with _lock:
        return _session(db, action, stage, reflection)


def _session(db, action, stage, reflection):
    key = "learning:" + LESSON_ID
    row = db.scalar(select(Activity).where(Activity.event_key == key).with_for_update())
    if not row:
        row = Activity(event_key=key, kind="learning_progress", count=1,
                       details={"curriculum_version": 2, "stage": 0, "stages": {}})
        db.add(row)
        db.flush()
    data = upgrade(row.details)
    at = data["stage"] if stage is None else stage
    if not 0 <= at < len(STAGES):
        raise CoachError(422, "Invalid self-analysis stage")
    state = {"done": False, "answered": False, **data["stages"].get(str(at), {})}
    group, mode, case = stage_case(at)
    if action == "reflect":
        if mode != "challenge" or not reflection:
            raise CoachError(422, "A reflection is required for this stage")
        assessment = reflection.get("assessment")
        reasoning = (reflection.get("reasoning") or "").strip()
        candidate = (reflection.get("candidate") or "").strip()
        if assessment not in LABELS or not reasoning or len(reasoning) > 600 or len(candidate) > 80:
            raise CoachError(422, "Choose an assessment and add a short reason")
        state.update(done=True, answered=True, reflection={
            "assessment": assessment, "candidate": candidate, "reasoning": reasoning})
    elif action == "reset":
        if mode != "challenge":
            raise CoachError(422, "Only reflections can be restarted")
        state["answered"] = False
    elif action == "next":
        if mode != "challenge":
            state["done"] = True
        if not state["done"] or (mode == "challenge" and not state["answered"]):
            raise CoachError(422, "Save your reflection first")
        data["stages"][str(at)] = state
        at = min(at + 1, len(STAGES) - 1)
        state = {"done": False, "answered": False, **data["stages"].get(str(at), {})}
        group, mode, case = stage_case(at)
    elif action != "open":
        raise CoachError(422, "Unknown self-analysis action")
    data["stages"][str(at)] = state
    data["stage"] = at
    completed = sorted(int(k) for k, v in data["stages"].items() if v.get("done"))
    if len(completed) == len(STAGES):
        event = "learning-complete:" + LESSON_ID
        if not db.scalar(select(Activity.id).where(Activity.event_key == event)):
            db.add(Activity(event_key=event, kind="learning_lesson_completed", count=1,
                            details={"lesson": LESSON_ID, "category": "calculation"}))
    row.details = data
    db.commit()
    main, alternative = study_lines(case)
    reveal = mode != "challenge" or state["answered"]
    return {"stage": at, "stages": list(STAGES), "completed": completed, "mode": mode,
            "group": MODULES[group][0], "title": MODULES[group][0] if mode == "theory" else case[0],
            "question": case[3] if mode != "theory" else "",
            "fen": main[0]["fen"], "colour": "white" if " w " in main[0]["fen"] else "black",
            "steps": reading_steps(group, mode, case, main, alternative) if reveal else [],
            "feedback": "", "done": state["done"], "answered": state["answered"], "wrong": False,
            "reflection": state.get("reflection") if mode == "challenge" else None,
            "reference_label": LABELS[LINES[case[0]][1]] if reveal and mode != "theory" else None}
