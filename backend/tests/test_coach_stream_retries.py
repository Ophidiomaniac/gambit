import json
import pytest
from ml.coaching import llm, coach_chain
from app.coach_stream import events


def test_sentence_limit_drains_upstream():
    consumed = []
    def source():
        for part in ["One. Two. Three. ", "Hidden."]:
            consumed.append(part)
            yield part
    assert "".join(coach_chain.short_stream(source())).strip() == "One. Two. Three."
    assert len(consumed) == 2


def test_stream_retries_and_resets_partial_output(monkeypatch):
    calls = []
    def once(*args):
        calls.append(1)
        if len(calls) == 1:
            yield "Partial"
            raise llm.CoachUnavailable("disconnected")
        yield "Complete"
    monkeypatch.setattr(llm, "_stream_once", once)
    monkeypatch.setattr(llm.time, "sleep", lambda _: None)
    result = list(llm.stream([]))
    assert result == ["Partial", llm.STREAM_RESET, "Complete"]
    assert len(calls) == 2
    assert [json.loads(line)["type"] for line in events(iter(result))] == ["text", "reset", "text", "done"]


def test_stream_failure_is_reported_after_three_retries(monkeypatch):
    calls = []
    def fail(*args):
        calls.append(1)
        raise llm.CoachUnavailable("Coach failed to generate a response.")
        yield
    monkeypatch.setattr(llm, "_stream_once", fail)
    monkeypatch.setattr(llm.time, "sleep", lambda _: None)
    result = [json.loads(line) for line in events(llm.stream([]))]
    assert len(calls) == 4
    assert result[-1]["type"] == "error"


def test_watched_video_is_persisted(client):
    video = client.get("/api/learning/watches").json()[0]
    assert not video["watched"]
    assert client.post("/api/learning/watches/" + video["id"] + "/watched").status_code == 200
    assert client.post("/api/learning/watches/" + video["id"] + "/watched").status_code == 200
    assert client.get("/api/learning/watches").json()[0]["watched"]
    assert client.post("/api/learning/watches/not-a-video/watched").status_code == 404


def test_discarded_video_stays_hidden(client):
    video = client.get("/api/learning/watches").json()[0]
    ident = video["id"]
    assert client.delete("/api/learning/watches/" + ident).status_code == 200
    assert client.delete("/api/learning/watches/" + ident).status_code == 200
    assert ident not in {v["id"] for v in client.get("/api/learning/watches").json()}
    assert client.delete("/api/learning/watches/not-a-video").status_code == 404


def test_opening_coach_stream_persists_feedback(client, monkeypatch):
    from app.main import app
    from app.database import get_db
    from app.models import Activity
    from ml.openings import curriculum
    from ml.openings.course import COURSE
    ident = COURSE[0].id
    session = app.dependency_overrides[get_db]()
    db = next(session)
    try:
        db.add(Activity(event_key="course:" + ident, kind="course_progress",
                        details={"stage": 9, "stages": {"9": {"pending": "e2e4",
                            "coach_input": {"played": "e4"}}}}))
        db.commit()
    finally:
        session.close()
    monkeypatch.setattr(curriculum.coach_chain, "stream", lambda *args: iter(["Consider ", "development."]))
    response = client.post(f"/api/openings/{ident}/coach")
    response.raise_for_status()
    assert "".join(json.loads(line).get("text", "") for line in response.text.splitlines()) == "Consider development."
    assert client.post(f"/api/openings/{ident}/coach").status_code == 404
