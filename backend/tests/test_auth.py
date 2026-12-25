from fastapi.testclient import TestClient
from app.main import app


def test_signup_login_and_logout():
    credentials = {"username": "owner", "password": "test-password-123"}
    with TestClient(app) as client:
        assert client.get("/api/auth/session").json()["signup_available"]
        assert client.post("/api/chess/position", json={"fen": "invalid"}).status_code == 401
        assert client.post("/api/auth/signup", json=credentials).status_code == 200
        assert not client.get("/api/auth/session").json()["signup_available"]
        assert client.post("/api/auth/signup", json=credentials).status_code == 409
        client.post("/api/auth/logout")
        assert not client.get("/api/auth/session").json()["authenticated"]
        assert client.post("/api/auth/login", json={**credentials, "password": "wrong-password"}).status_code == 401
        assert client.post("/api/auth/login", json=credentials).status_code == 200
        assert client.get("/api/auth/session").json()["authenticated"]
