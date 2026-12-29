import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool
from app.database import Base, get_db
from app import models
from app.main import app


@pytest.fixture(scope="session", autouse=True)
def close_endgame_engine_after_tests():
    yield
    from ml.endgames.engine import close
    close()


@pytest.fixture(autouse=True)
def isolated_database(monkeypatch):
    monkeypatch.setenv("GAMBIT_SESSION_SECRET", "test-session-secret")
    monkeypatch.setenv("GAMBIT_COACH_WORKERS", "1")
    from ml.coaching import study
    from app import reviews
    # Run background jobs deterministically inside TestClient requests.
    monkeypatch.setattr(reviews, "dispatch_review", lambda fn, *args: fn(*args))
    monkeypatch.setattr(study, "schedule", lambda *args: None)
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    def override():
        with Session(engine) as session:
            yield session
    app.dependency_overrides[get_db] = override
    yield
    app.dependency_overrides.pop(get_db, None)
    engine.dispose()


@pytest.fixture
def client():
    with TestClient(app) as client:
        client.post("/api/auth/signup", json={"username": "owner", "password": "test-password-123"}).raise_for_status()
        yield client


@pytest.fixture
def review_coach_model(monkeypatch):
    from ml.coaching import llm
    import json
    def complete(messages, **kwargs):
        if kwargs.get("reasoning_effort") == "medium":
            evidence = json.loads(messages[-1]["content"])["evidence"]
            return json.dumps({"inferences": [{"inference": "The alternative develops a piece.",
                                                "evidence": [next(iter(evidence))]}]}), "test-model"
        return '{"wrong":"The move changes the central control.","better":"The alternative develops a piece."}', "test-model"
    monkeypatch.setattr(llm, "complete", complete)
