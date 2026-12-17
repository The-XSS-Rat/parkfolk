"""Register, log in, log out, who am I."""
from __future__ import annotations

import re

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from ..auth import RateLimiter, create_session, hash_password, verify_password
from ..config import Settings
from ..errors import GameError
from ..models import SessionToken, User
from .deps import COOKIE, current_user, get_db, get_settings

router = APIRouter(prefix="/auth", tags=["auth"])
_USERNAME = re.compile(r"^[A-Za-z0-9_\-]{3,32}$")


class RegisterBody(BaseModel):
    username: str
    email: str
    password: str


class LoginBody(BaseModel):
    username: str
    password: str


def user_out(u: User) -> dict:
    return {"id": u.id, "username": u.username}


def _set_cookie(resp: Response, token: str, settings: Settings) -> None:
    resp.set_cookie(COOKIE, token, httponly=True, samesite="lax", secure=settings.secure_cookies,
                    max_age=60 * 60 * 24 * 30, path="/")


def _limit(request: Request, which: str) -> None:
    """Per-IP limits kept on the app: login 10/min, register 30/min."""
    st = request.app.state
    if not hasattr(st, "limiters"):
        st.limiters = {"login": RateLimiter(10, 60), "register": RateLimiter(30, 60)}
    ip = request.client.host if request.client else "?"
    if not st.limiters[which].allow(ip):
        raise GameError(429, "rate_limited", "Too many attempts; wait a minute.")


@router.post("/register")
def register(body: RegisterBody, request: Request, response: Response,
             db: Session = Depends(get_db), settings: Settings = Depends(get_settings)) -> dict:
    _limit(request, "register")
    if not _USERNAME.match(body.username):
        raise GameError(422, "bad_username", "Username: 3–32 letters, digits, _ or -.")
    if len(body.password) < 8:
        raise GameError(422, "bad_password", "Password must be at least 8 characters.")
    if "@" not in body.email or len(body.email) > 254:
        raise GameError(422, "bad_email", "Please give a valid email address.")
    if db.scalar(select(User).where(func.lower(User.username) == body.username.lower())):
        raise GameError(409, "username_taken", "That username is taken.")
    user = User(username=body.username, email=body.email.strip(),
                password_hash=hash_password(body.password), unlocks=[], completed=[], points=0)
    db.add(user)
    db.flush()
    token = create_session(db, user)
    db.commit()
    _set_cookie(response, token, settings)
    return user_out(user)


@router.post("/login")
def login(body: LoginBody, request: Request, response: Response,
          db: Session = Depends(get_db), settings: Settings = Depends(get_settings)) -> dict:
    _limit(request, "login")
    user = db.scalar(select(User).where(func.lower(User.username) == body.username.lower()))
    if user is None or not verify_password(body.password, user.password_hash):
        raise GameError(401, "bad_credentials", "Wrong username or password.")
    token = create_session(db, user)
    db.commit()
    _set_cookie(response, token, settings)
    return user_out(user)


@router.post("/logout")
def logout(request: Request, response: Response, db: Session = Depends(get_db)) -> dict:
    token = request.cookies.get(COOKIE)
    if token:
        db.execute(delete(SessionToken).where(SessionToken.token == token))
        db.commit()
    response.delete_cookie(COOKIE, path="/")
    return {}


@router.get("/me")
def me(user: User = Depends(current_user)) -> dict:
    return user_out(user)
