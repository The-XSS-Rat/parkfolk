"""Test-only endpoints. Mounted only when PARKGAME_TEST_MODE=1 — never in production."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from .. import games as G
from .. import turns as T
from ..config import Settings
from ..errors import GameError
from ..hub import Hub
from ..models import Outbox, User
from ..worker import process_jobs
from .deps import current_user, get_db, get_hub, get_settings

router = APIRouter(prefix="/test", tags=["test"])


class PointsBody(BaseModel):
    points: int


@router.post("/games/{gid}/close-turn")
def close_turn(gid: int, db: Session = Depends(get_db), user: User = Depends(current_user),
               settings: Settings = Depends(get_settings), hub: Hub = Depends(get_hub)) -> dict:
    """Close the current turn now (as if the deadline passed) and run its jobs before returning."""
    game = G.get_game(db, gid)
    G.my_player(game, user)
    T.close_turn(db, game, settings, hub)
    process_jobs(db, settings, hub, game_id=game.id)
    db.refresh(game)
    return G.game_detail(db, game, user)


@router.post("/me/points")
def set_points(body: PointsBody, db: Session = Depends(get_db), user: User = Depends(current_user)) -> dict:
    """Give the signed-in user a points balance, to test unlocks without playing a whole game."""
    if body.points < 0:
        raise GameError(422, "bad_points", "points must be >= 0")
    user.points = body.points
    db.commit()
    return {"points": user.points}


@router.get("/outbox")
def outbox(db: Session = Depends(get_db), user: User = Depends(current_user)) -> list[dict]:
    rows = db.query(Outbox).filter(Outbox.user_id == user.id).order_by(Outbox.id).all()
    return [{"subject": r.subject, "body": r.body} for r in rows]
