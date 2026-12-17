"""Player profile, point-funded unlocks, clans and the scenario list (design §5.1a)."""
from __future__ import annotations

import re
import secrets

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .errors import GameError, conflict, forbidden, invalid, not_found
from .models import Clan, User
from .progression import (
    DIFFICULTIES, DIFFICULTY, SCENARIOS, UNLOCK_BY_KEY, UNLOCKS, difficulty_unlocked,
    scenario_unlocked,
)

CLAN_MAX_MEMBERS = 4
SCENARIO_BY_KEY = SCENARIOS


def invite_code() -> str:
    return secrets.token_urlsafe(6).replace("-", "x").replace("_", "y").upper()[:8]


# ---------------------------------------------------------------- views

def clan_info(clan: Clan, viewer: User | None = None) -> dict:
    member = viewer is not None and viewer.clan_id == clan.id
    return {
        "id": clan.id,
        "name": clan.name,
        "tag": clan.tag,
        "points": clan.points,
        "invite_code": clan.invite_code if member else None,
        "leader_user_id": clan.leader_user_id,
        "members": [{"user_id": u.id, "username": u.username} for u in clan.members],
        "unlocks": list(clan.unlocks or []),
        "completed": list(clan.completed or []),
    }


def profile(user: User) -> dict:
    owned = set(user.unlocks or [])
    return {
        "user_id": user.id,
        "username": user.username,
        "points": user.points,
        "unlocks": sorted(owned),
        "clan": clan_info(user.clan, user) if user.clan else None,
        "completed": list(user.completed or []),
        "unlock_shop": [
            {"key": u["key"], "name": u["name"], "cost": u["cost"], "items": list(u["items"]),
             "owned": u["key"] in owned}
            for u in UNLOCKS
        ],
    }


def scenarios_for(user: User) -> list[dict]:
    clan = user.clan
    clan_pts = clan.points if clan else None
    clan_done = list(clan.completed or []) if clan else []
    mine = list(user.completed or [])
    out = []
    for scn in SCENARIOS.values():
        diffs = []
        for d in DIFFICULTIES:
            diffs.append({
                "key": d,
                "unlocked": (not scn.clan_only) and difficulty_unlocked(scn, d, mine, None),
                "clan_unlocked": clan is not None and difficulty_unlocked(scn, d, clan_done, clan_pts),
                "completed": any(c["scenario"] == scn.key and c["difficulty"] == d for c in mine),
                "target": scn.goal_target(d),
            })
        out.append({
            "key": scn.key,
            "name": scn.name,
            "description": scn.description,
            "clan_only": scn.clan_only,
            "goal": {"metric": scn.metric, "target": scn.target},
            "months": scn.months,
            "unlocked": (not scn.clan_only) and scenario_unlocked(scn, mine, None),
            "clan_unlocked": clan is not None and scenario_unlocked(scn, clan_done, clan_pts),
            "difficulties": diffs,
            "preview_terrain": scn.terrain(),
            "rain_factor": scn.rain_factor,
            "clan_points_required": scn.clan_points_required,
        })
    return out


# ---------------------------------------------------------------- unlocks

def unlock_for_user(db: Session, user: User, key: str) -> dict:
    u = UNLOCK_BY_KEY.get(key)
    if u is None:
        raise not_found("unlock")
    owned = list(user.unlocks or [])
    if key in owned:
        raise conflict("already_owned", "You already own this unlock.")
    if user.points <= u["cost"]:
        raise invalid("not_enough_points", f"Needs {u['cost']} points, you have {user.points}.")
    user.points -= u["cost"]
    user.unlocks = owned + [key]
    db.commit()
    return profile(user)


def unlock_for_clan(db: Session, user: User, clan_id: int, key: str) -> dict:
    clan = db.get(Clan, clan_id)
    if clan is None:
        raise not_found("clan")
    if clan.leader_user_id != user.id:
        raise forbidden("Only the clan leader can spend clan points.")
    u = UNLOCK_BY_KEY.get(key)
    if u is None:
        raise not_found("unlock")
    owned = list(clan.unlocks or [])
    if key in owned:
        raise conflict("already_owned", "The clan already owns this unlock.")
    if clan.points < u["cost"]:
        raise invalid("not_enough_points", f"Needs {u['cost']} clan points, the clan has {clan.points}.")
    clan.points -= u["cost"]
    clan.unlocks = owned + [key]
    db.commit()
    return clan_info(clan, user)


# ---------------------------------------------------------------- clans

_TAG = re.compile(r"^[A-Za-z0-9]{2,5}$")


def create_clan(db: Session, user: User, name: str, tag: str) -> dict:
    name = name.strip()
    if not 3 <= len(name) <= 40:
        raise invalid("bad_name", "Clan name must be 3–40 characters.")
    if not _TAG.match(tag):
        raise invalid("bad_tag", "Clan tag must be 2–5 letters or digits.")
    if user.clan_id is not None:
        raise conflict("already_in_clan", "Leave your current clan first.")
    taken = db.scalar(select(Clan).where(
        (func.lower(Clan.name) == name.lower()) | (func.upper(Clan.tag) == tag.upper())))
    if taken:
        raise conflict("clan_exists", "A clan with that name or tag already exists.")
    clan = Clan(name=name, tag=tag.upper(), invite_code=invite_code(), leader_user_id=user.id,
                unlocks=[], completed=[], points=0)
    db.add(clan)
    db.flush()
    user.clan_id = clan.id
    db.commit()
    db.refresh(clan)
    return clan_info(clan, user)


def join_clan(db: Session, user: User, code: str) -> dict:
    clan = db.scalar(select(Clan).where(Clan.invite_code == code.strip().upper()))
    if clan is None:
        raise not_found("clan")
    if user.clan_id == clan.id:
        return clan_info(clan, user)
    if user.clan_id is not None:
        raise conflict("already_in_clan", "Leave your current clan first.")
    if len(clan.members) >= CLAN_MAX_MEMBERS:
        raise conflict("clan_full", f"A clan has at most {CLAN_MAX_MEMBERS} members.")
    user.clan_id = clan.id
    db.commit()
    db.refresh(clan)
    return clan_info(clan, user)


def leave_clan(db: Session, user: User) -> None:
    clan = user.clan
    if clan is None:
        raise conflict("not_in_clan", "You are not in a clan.")
    user.clan_id = None
    db.flush()
    db.refresh(clan)
    if not clan.members:
        db.delete(clan)
    elif clan.leader_user_id == user.id:
        clan.leader_user_id = clan.members[-1].id  # longest-standing member
    db.commit()


def get_clan(db: Session, clan_id: int, viewer: User) -> dict:
    clan = db.get(Clan, clan_id)
    if clan is None:
        raise not_found("clan")
    return clan_info(clan, viewer)


def check_scenario_access(user: User, scenario: str, difficulty: str, mode: str) -> None:
    """Raise unless `user` may host `scenario` at `difficulty` in `mode`."""
    scn = SCENARIO_BY_KEY.get(scenario)
    if scn is None:
        raise not_found("scenario")
    if difficulty not in DIFFICULTY:
        raise invalid("bad_difficulty", f"Difficulty must be one of {', '.join(DIFFICULTIES)}.")
    clan = user.clan
    if scn.clan_only:
        if mode not in ("coop", "clan_vs") or clan is None:
            raise GameError(403, "clan_only", "This is a clan challenge: play it in Co-op or Clan VS with your clan.")
        if not difficulty_unlocked(scn, difficulty, list(clan.completed or []), clan.points):
            raise GameError(403, "locked", "Your clan has not unlocked this challenge yet.")
        return
    done = list(user.completed or [])
    if clan is not None and mode in ("coop", "clan_vs"):
        done += list(clan.completed or [])
    if not difficulty_unlocked(scn, difficulty, done, None):
        raise GameError(403, "locked", "You have not unlocked this scenario at that difficulty yet.")
