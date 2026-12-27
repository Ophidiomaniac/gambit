import threading
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AccountGame, Activity, AnalyzedMove, Game, GameAnalysis, utcnow
from ml.coaching import evidence, learner, llm, prompts, coach_chain
from ml.coaching.models import CoachLesson, CoachMessage, CoachThread

generation_lock = threading.Lock()


class CoachError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


def position(db: Session, analysis_id: int, ply: int):
    run = db.get(GameAnalysis, analysis_id)
    if not run or run.status != "complete":
        raise CoachError(404, "Completed analysis not found")
    move = db.get(AnalyzedMove, (analysis_id, ply))
    if not move:
        raise CoachError(404, "Analyzed move not found")
    try:
        return evidence.position_evidence(move, rich=True)
    except ValueError as exc:
        raise CoachError(422, "Stored position is invalid") from exc


def thread_for(db, analysis_id, ply):
    return db.scalar(select(CoachThread).where(CoachThread.analysis_id == analysis_id, CoachThread.ply == ply))


def history_for(db, thread):
    if not thread:
        return []
    return list(db.scalars(select(CoachMessage).where(CoachMessage.thread_id == thread.id).order_by(CoachMessage.id)))


def message_data(item):
    return {"id": item.id, "role": item.role, "content": item.content, "model": item.model,
            "created_at": item.created_at}


def session_data(db, analysis_id, ply):
    facts = position(db, analysis_id, ply)
    thread = thread_for(db, analysis_id, ply)
    return {"evidence": facts, "messages": [message_data(m) for m in history_for(db, thread)],
            "saved": bool(thread and db.scalar(select(CoachLesson.id).where(CoachLesson.thread_id == thread.id)))}


def ask(db, analysis_id, ply, question):
    facts = position(db, analysis_id, ply)
    if not generation_lock.acquire(blocking=False):
        raise CoachError(409, "The coach is answering another question. Try again shortly.")
    try:
        thread = thread_for(db, analysis_id, ply)
        history = history_for(db, thread)
        facts["learner_context"] = learner.context(db, analysis_id, facts)
        try:
            answer, model = coach_chain.generate("question", {
                "position": prompts.review_data(facts), "question": question,
                "learner_context": facts.get("learner_context"),
                "history": [{"role": item.role, "content": item.content[:1400]} for item in history[-4:]],
            })
        except llm.CoachUnavailable as exc:
            raise CoachError(503, str(exc)) from exc
        if not thread:
            thread = CoachThread(analysis_id=analysis_id, ply=ply)
            db.add(thread)
            db.flush()
        db.add_all([
            CoachMessage(thread_id=thread.id, role="user", content=question, evidence={}),
            CoachMessage(thread_id=thread.id, role="assistant", content=answer, evidence=facts,
                         model=model, prompt_version=prompts.VERSION),
        ])
        db.commit()
        return session_data(db, analysis_id, ply)
    finally:
        generation_lock.release()


def save_lesson(db, analysis_id, ply):
    facts = position(db, analysis_id, ply)
    thread = thread_for(db, analysis_id, ply)
    history = history_for(db, thread)
    answer = next((m for m in reversed(history) if m.role == "assistant"), None)
    if not answer:
        raise CoachError(409, "Ask the coach before saving a lesson")
    existing = db.scalar(select(CoachLesson).where(CoachLesson.thread_id == thread.id))
    if not existing:
        existing = CoachLesson(thread_id=thread.id, message_id=answer.id, tags=facts["tags"])
        db.add(existing)
        db.add(Activity(event_key=f"coach-lesson:{thread.id}", kind="coach_lesson", count=1,
                        details={"analysis_id": analysis_id, "ply": ply}))
        db.commit()
    return {"id": existing.id}


def lessons(db):
    rows = db.execute(select(CoachLesson, CoachThread, CoachMessage).join(
        CoachThread, CoachLesson.thread_id == CoachThread.id).join(
        CoachMessage, CoachLesson.message_id == CoachMessage.id).order_by(CoachLesson.due_at)).all()
    return [{"id": lesson.id, "analysis_id": thread.analysis_id, "game_id": db.get(GameAnalysis, thread.analysis_id).game_id, "ply": thread.ply,
             "tags": lesson.tags, "content": message.content, "due_at": lesson.due_at,
             "repetitions": lesson.repetitions} for lesson, thread, message in rows]


def review_lesson(db, lesson_id):
    lesson = db.get(CoachLesson, lesson_id)
    if not lesson:
        raise CoachError(404, "Lesson not found")
    lesson.repetitions += 1
    lesson.due_at = utcnow() + timedelta(days=min(30, 2 ** min(lesson.repetitions - 1, 5)))
    db.add(Activity(event_key=f"coach-review:{lesson.id}:{lesson.repetitions}", kind="coach_review",
                    count=1, details={"lesson_id": lesson.id}))
    db.commit()
    return {"id": lesson.id, "due_at": lesson.due_at, "repetitions": lesson.repetitions}


def weaknesses(db):
    # Only the latest completed analysis per game contributes to the report.
    runs = list(db.scalars(select(GameAnalysis).where(GameAnalysis.status == "complete")
                           .order_by(GameAnalysis.game_id, GameAnalysis.version.desc())))
    seen, counts = set(), {}
    for run in runs:
        if run.game_id in seen:
            continue
        seen.add(run.game_id)
        game = db.get(Game, run.game_id)
        colours = set(db.scalars(select(AccountGame.colour).where(AccountGame.game_id == run.game_id)))
        if not colours and game and game.owner_colour:
            colours.add(game.owner_colour)
        if len(colours) != 1:
            continue
        for move in db.scalars(select(AnalyzedMove).where(AnalyzedMove.analysis_id == run.id)):
            if move.colour not in colours:
                continue
            tags = evidence.position_evidence(move)["tags"]
            for tag in (t for t in tags if t != "forced"):
                counts[tag] = counts.get(tag, 0) + 1
    return counts
