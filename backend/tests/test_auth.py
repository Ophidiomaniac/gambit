import os
from fastapi.testclient import TestClient
from app.main import app


def test_login_required_and_logout():
    with TestClient(app) as client:
        assert client.post("/api/chess/position", json={"fen": "invalid"}).status_code == 401
        assert client.post("/api/auth/login", json={"password": "incorrect"}).status_code == 401
        assert client.post("/api/auth/login", json={"password": os.environ["GAMBIT_LOGIN_PASSWORD"]}).status_code == 200
        assert client.get("/api/auth/session").json()["authenticated"]
        client.post("/api/auth/logout")
        assert not client.get("/api/auth/session").json()["authenticated"]
        assert client.post("/api/chess/position", json={"fen": "invalid"}).status_code == 401
