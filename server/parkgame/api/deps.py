"""Request dependencies: DB session, settings, hub and the signed-in user."""
from __future__ import annotations

from typing import Iterator

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from ..auth import user_for_token
from ..config import Settings
from ..errors import GameError
from ..hub import Hub
from ..models import User

COOKIE = "session"


def get_db(request: Request) -> Iterator[Session]:
    db = request.app.state.sessionmaker()
    try:
        yield db
    finally:
        db.close()


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_hub(request: Request) -> Hub:
    return request.app.state.hub


def current_user(request: Request, db: Session = Depends(get_db)) -> User:
    user = user_for_token(db, request.cookies.get(COOKIE))
    if user is None:
        raise GameError(401, "not_authenticated", "Please log in.")
    return user
