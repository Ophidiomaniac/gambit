from fastapi.testclient import TestClient
from app.main import app


def test_health_dependencies():
    response = TestClient(app).get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"app": "gambit", "database": "ok", "stockfish": "ok"}
