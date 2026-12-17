"""Scenarios, profile, point-funded unlocks and clans (contract delta v2)."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from .. import accounts as A
from ..models import User
from .deps import current_user, get_db

router = APIRouter(tags=["progression"])


class KeyBody(BaseModel):
    key: str


class ClanBody(BaseModel):
    name: str
    tag: str


class CodeBody(BaseModel):
    invite_code: str


@router.get("/scenarios")
def scenarios(user: User = Depends(current_user)) -> list[dict]:
    return A.scenarios_for(user)


@router.get("/me/profile")
def profile(user: User = Depends(current_user)) -> dict:
    return A.profile(user)


@router.post("/me/unlock")
def unlock(body: KeyBody, db: Session = Depends(get_db), user: User = Depends(current_user)) -> dict:
    return A.unlock_for_user(db, user, body.key)


@router.post("/clans")
def create_clan(body: ClanBody, db: Session = Depends(get_db), user: User = Depends(current_user)) -> dict:
    return A.create_clan(db, user, body.name, body.tag)


@router.post("/clans/join")
def join_clan(body: CodeBody, db: Session = Depends(get_db), user: User = Depends(current_user)) -> dict:
    return A.join_clan(db, user, body.invite_code)


@router.post("/clans/leave")
def leave_clan(db: Session = Depends(get_db), user: User = Depends(current_user)) -> dict:
    A.leave_clan(db, user)
    return {}


@router.get("/clans/{clan_id}")
def get_clan(clan_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)) -> dict:
    return A.get_clan(db, clan_id, user)


@router.post("/clans/{clan_id}/unlock")
def clan_unlock(clan_id: int, body: KeyBody, db: Session = Depends(get_db),
                user: User = Depends(current_user)) -> dict:
    return A.unlock_for_clan(db, user, clan_id, body.key)
