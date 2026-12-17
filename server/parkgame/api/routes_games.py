"""Games, parks, turns and results (contract tables v1 + v2)."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import games as G
from .. import turns as T
from ..catalog import public_catalog
from ..config import Settings
from ..errors import GameError
from ..hub import Hub
from ..models import Game, Player, ReplayRecord, User
from ..park import public_state
from .deps import current_user, get_db, get_hub, get_settings

router = APIRouter(tags=["games"])


class CreateGame(BaseModel):
    name: str
    mode: str = "vs"
    scenario: str = "meadow"
    difficulty: str = "easy"
    max_months: int | None = None
    turn_hours: float | None = None


class JoinBody(BaseModel):
    invite_code: str


class ActionsBody(BaseModel):
    actions: list[dict[str, Any]]


@router.get("/catalog")
def catalog() -> dict:
    return public_catalog()


@router.post("/games")
def create_game(body: CreateGame, db: Session = Depends(get_db), user: User = Depends(current_user),
                settings: Settings = Depends(get_settings)) -> dict:
    game = G.create_game(db, user, settings, **body.model_dump())
    return G.game_detail(db, game, user)


@router.get("/games")
def list_games(db: Session = Depends(get_db), user: User = Depends(current_user)) -> list[dict]:
    games = db.scalars(select(Game).join(Player).where(Player.user_id == user.id)
                       .order_by(Game.id.desc())).all()
    return [G.game_summary(g) for g in games]


@router.post("/games/join")
def join(body: JoinBody, db: Session = Depends(get_db), user: User = Depends(current_user)) -> dict:
    game = G.join_game(db, user, body.invite_code)
    return G.game_detail(db, game, user)


@router.get("/games/{gid}")
def detail(gid: int, db: Session = Depends(get_db), user: User = Depends(current_user)) -> dict:
    return G.game_detail(db, G.get_game(db, gid), user)


@router.post("/games/{gid}/start")
def start(gid: int, db: Session = Depends(get_db), user: User = Depends(current_user)) -> dict:
    game = G.start_game(db, user, G.get_game(db, gid))
    return G.game_detail(db, game, user)


@router.get("/games/{gid}/park")
def my_park(gid: int, db: Session = Depends(get_db), user: User = Depends(current_user)) -> dict:
    return T.my_draft(db, G.get_game(db, gid), user)


@router.get("/games/{gid}/parks/{park_id}")
def other_park(gid: int, park_id: int, db: Session = Depends(get_db),
               user: User = Depends(current_user)) -> dict:
    game = G.get_game(db, gid)
    G.my_player(game, user)
    park = next((pk for pk in game.parks if pk.id == park_id), None)
    if park is None:
        raise GameError(404, "not_found", "park not found")
    return public_state(park.committed, locked=False)


@router.post("/games/{gid}/park/actions")
def actions(gid: int, body: ActionsBody, db: Session = Depends(get_db),
            user: User = Depends(current_user)) -> dict:
    return T.apply_player_actions(db, G.get_game(db, gid), user, body.actions)


@router.post("/games/{gid}/park/reset")
def reset(gid: int, db: Session = Depends(get_db), user: User = Depends(current_user)) -> dict:
    return T.reset_draft(db, G.get_game(db, gid), user)


@router.post("/games/{gid}/end-turn")
def end_turn(gid: int, db: Session = Depends(get_db), user: User = Depends(current_user),
             settings: Settings = Depends(get_settings), hub: Hub = Depends(get_hub)) -> dict:
    game = G.get_game(db, gid)
    T.end_turn(db, game, user, settings, hub)
    db.refresh(game)
    return G.game_detail(db, game, user)


@router.get("/games/{gid}/results/{month}")
def results(gid: int, month: int, park_id: int | None = None, db: Session = Depends(get_db),
            user: User = Depends(current_user)) -> dict:
    return T.month_result(db, G.get_game(db, gid), user, month, park_id)


@router.get("/games/{gid}/results/{month}/replay/{day}")
def replay(gid: int, month: int, day: int, db: Session = Depends(get_db),
           user: User = Depends(current_user)) -> dict:
    game = G.get_game(db, gid)
    me = G.my_player(game, user)
    if (game.last_result_month or 0) < month:
        raise GameError(404, "not_found", "No replay for that month yet.")
    rec = db.scalar(select(ReplayRecord).where(
        ReplayRecord.park_id == me.park_id, ReplayRecord.month == month, ReplayRecord.day == day))
    if rec is None:
        raise GameError(404, "not_found", "No replay for that day.")
    return rec.data
