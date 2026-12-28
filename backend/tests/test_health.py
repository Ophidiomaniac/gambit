from fastapi.testclient import TestClient
from sqlalchemy import create_engine
import app.main as main
from app.main import app


def test_health_dependencies(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "sqlite://")
    monkeypatch.setattr(main, "create_engine", lambda *args, **kwargs: create_engine("sqlite://"))
    response = TestClient(app).get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"app": "gambit", "database": "ok", "stockfish": "ok"}
