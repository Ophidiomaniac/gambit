import hashlib
import hmac
import os
import secrets
import time

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field
from starlette.responses import JSONResponse

router = APIRouter(prefix="/api/auth", tags=["auth"])
COOKIE = "gambit_session"
TTL = 12 * 60 * 60
attempts = {}


def signature(payload: str) -> str:
    key = os.environ.get("GAMBIT_SESSION_SECRET", "")
    if not key:
        return ""
    return hmac.new(key.encode(), payload.encode(), hashlib.sha256).hexdigest()


def authenticated(request: Request) -> bool:
    token = request.cookies.get(COOKIE, "")
    try:
        expires, nonce, sig = token.split(".")
        payload = expires + "." + nonce
        expected = signature(payload)
        return bool(expected and int(expires) > time.time() and hmac.compare_digest(sig, expected))
    except (ValueError, TypeError):
        return False


class Login(BaseModel):
    password: str = Field(max_length=256)


@router.post("/login")
def login(body: Login, request: Request, response: Response):
    key = request.client.host if request.client else "local"
    now = time.time()
    failures = [t for t in attempts.get(key, []) if now - t < 60]
    if len(failures) >= 10:
        raise HTTPException(429, "Too many attempts. Try again in a minute.")
    password = os.environ.get("GAMBIT_LOGIN_PASSWORD", "")
    if not password or not signature("config"):
        raise HTTPException(503, "Login is not configured")
    if not hmac.compare_digest(body.password.encode(), password.encode()):
        attempts[key] = failures + [now]
        raise HTTPException(401, "Incorrect password")
    attempts.pop(key, None)
    payload = str(int(now) + TTL) + "." + secrets.token_hex(16)
    response.set_cookie(COOKIE, payload + "." + signature(payload), max_age=TTL,
                        httponly=True, samesite="strict", secure=os.environ.get("GAMBIT_SECURE_COOKIE") == "true", path="/")
    return {"authenticated": True}


@router.get("/session")
def session(request: Request):
    return {"authenticated": authenticated(request)}


@router.post("/logout")
def logout(response: Response):
    response.delete_cookie(COOKIE, path="/", httponly=True, samesite="strict")
    return {"authenticated": False}


class AuthGate:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and scope["path"].startswith("/api/"):
            path = scope["path"]
            if path != "/api/health" and not path.startswith("/api/auth/"):
                if not authenticated(Request(scope)):
                    await JSONResponse({"detail": "Login required"}, status_code=401)(scope, receive, send)
                    return
        await self.app(scope, receive, send)
