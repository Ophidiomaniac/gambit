import hashlib
import hmac
import os
import re
import secrets
import time

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from starlette.responses import JSONResponse
from app.database import get_db
from app.models import Owner

router = APIRouter(prefix="/api/auth", tags=["auth"])
COOKIE = "gambit_session"
TTL = 90 * 24 * 60 * 60
attempts = {}


def signature(payload: str) -> str:
    key = os.environ.get("GAMBIT_SESSION_SECRET", "")
    return hmac.new(key.encode(), ("gambit-owner-v1:" + payload).encode(), hashlib.sha256).hexdigest() if key else ""


def authenticated(request: Request) -> bool:
    try:
        expires, nonce, sig = request.cookies.get(COOKIE, "").split(".")
        expected = signature(expires + "." + nonce)
        return bool(expected and int(expires) > time.time() and hmac.compare_digest(sig, expected))
    except (ValueError, TypeError):
        return False


def set_session(response: Response):
    payload = str(int(time.time()) + TTL) + "." + secrets.token_hex(16)
    sig = signature(payload)
    if not sig:
        raise HTTPException(503, "Session signing is not configured")
    response.set_cookie(COOKIE, payload + "." + sig, max_age=TTL, httponly=True,
                        samesite="strict", secure=os.environ.get("GAMBIT_SECURE_COOKIE") == "true", path="/")


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=16384, r=8, p=1)
    return salt.hex() + ":" + digest.hex()


def verify_password(password: str, encoded: str) -> bool:
    try:
        salt, digest = encoded.split(":")
        actual = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=16384, r=8, p=1)
        return hmac.compare_digest(actual.hex(), digest)
    except ValueError:
        return False


class Credentials(BaseModel):
    username: str = Field(min_length=3, max_length=32, pattern=r"^[a-zA-Z0-9_]+$")
    password: str = Field(min_length=10, max_length=128)


def rate_key(request: Request):
    key = request.client.host if request.client else "local"
    now = time.time()
    failures = [t for t in attempts.get(key, []) if now - t < 60]
    if len(failures) >= 10:
        raise HTTPException(429, "Too many attempts. Try again in a minute.")
    return key, failures


@router.post("/signup")
def signup(body: Credentials, response: Response, db: Session = Depends(get_db)):
    if db.get(Owner, 1):
        raise HTTPException(409, "The owner account already exists")
    if not signature("config"):
        raise HTTPException(503, "Session signing is not configured")
    db.add(Owner(id=1, username=body.username.lower(), password_hash=hash_password(body.password)))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "The owner account already exists")
    set_session(response)
    return {"authenticated": True}


@router.post("/login")
def login(body: Credentials, request: Request, response: Response, db: Session = Depends(get_db)):
    key, failures = rate_key(request)
    owner = db.get(Owner, 1)
    if not owner or owner.username != body.username.lower() or not verify_password(body.password, owner.password_hash):
        attempts[key] = failures + [time.time()]
        raise HTTPException(401, "Incorrect username or password")
    attempts.pop(key, None)
    set_session(response)
    return {"authenticated": True}


@router.get("/session")
def session(request: Request, response: Response, db: Session = Depends(get_db)):
    valid = authenticated(request)
    if valid:
        set_session(response)
    return {"authenticated": valid, "signup_available": db.get(Owner, 1) is None}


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
