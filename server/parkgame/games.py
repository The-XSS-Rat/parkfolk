"""Games and teams: hosting, joining for each mode, starting, and the views the API returns.

Every park belongs to a team (one ParkRecord); players join a team (design §5.1a)."""
from __future__ import annotations

import copy
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from .accounts import SCENARIO_BY_KEY, check_scenario_access, invite_code
from .config import Settings
from .errors import GameError, conflict, forbidden, invalid, not_found
from .models import Clan, Game, MonthResultRecord, ParkRecord, Player, User, utcnow
from .park import new_park, park_value
from .progression import DIFFICULTY, items_for_unlocks

MODES = ("solo", "coop", "vs", "clan_vs")
MAX_TEAMS = {"solo": 1, "coop": 1, "vs": 8, "clan_vs": 4}
MAX_PER_TEAM = {"solo": 1, "coop": 8, "vs": 1, "clan_vs": 4}
MIN_TEAMS_TO_START = {"solo": 1, "coop": 1, "vs": 2, "clan_vs": 2}


# ---------------------------------------------------------------- lookups

def get_game(db: Session, gid: int) -> Game:
    game = db.get(Game, gid)
    if game is None:
        raise not_found("game")
    return game


def my_player(game: Game, user: User) -> Player:
    for p in game.players:
        if p.user_id == user.id:
            return p
    raise forbidden("You are not in this game.")


def team_players(game: Game, park_id: int) -> list[Player]:
    return [p for p in game.players if p.park_id == park_id]


def is_clan_game(game: Game, park: ParkRecord) -> bool:
    return park.clan_id is not None and game.mode in ("coop", "clan_vs")


def available_for(db: Session, game: Game, park: ParkRecord) -> list[str]:
    """Catalog keys this team may build: starter set + every member's and the clan's unlocks."""
    keys: set[str] = set()
    for p in team_players(game, park.id):
        keys |= set(p.user.unlocks or [])
    if park.clan_id is not None:
        clan = db.get(Clan, park.clan_id)
        if clan:
            keys |= set(clan.unlocks or [])
    return items_for_unlocks(keys)


def refresh_available(db: Session, game: Game) -> None:
    for park in game.parks:
        av = available_for(db, game, park)
        for attr in ("committed", "draft"):
            st = dict(getattr(park, attr))
            st["available"] = av
            setattr(park, attr, st)


# ---------------------------------------------------------------- creating teams

def _new_team(db: Session, game: Game, name: str, clan: Clan | None = None) -> ParkRecord:
    scn = SCENARIO_BY_KEY[game.scenario]
    park = ParkRecord(game_id=game.id, name=name[:60], committed={}, draft={},
                      clan_id=clan.id if clan else None)
    db.add(park)
    db.flush()
    state = new_park(park.id, park.name, terrain=scn.terrain(), available=None,
                     start_money=DIFFICULTY[game.difficulty].start_money)
    park.committed = state
    park.draft = copy.deepcopy(state)
    game.parks.append(park)
    return park


def _team_name(game: Game, user: User, clan: Clan | None) -> str:
    if game.mode == "coop":
        return game.name
    if game.mode == "clan_vs" and clan is not None:
        return f"[{clan.tag}] {clan.name}"
    return f"{user.username}'s Park"


def _add_player(db: Session, game: Game, user: User, is_host: bool) -> Player:
    clan = user.clan
    park: ParkRecord | None = None
    if game.mode == "coop" and game.parks:
        park = game.parks[0]
    elif game.mode == "clan_vs":
        if clan is None:
            raise GameError(403, "clan_required", "Join a clan to play Clan VS.")
        park = next((pk for pk in game.parks if pk.clan_id == clan.id), None)
    if park is None:
        if len(game.parks) >= MAX_TEAMS[game.mode]:
            raise conflict("game_full", "This game has no room for another team.")
        park = _new_team(db, game, _team_name(game, user, clan),
                         clan if game.mode == "clan_vs" else None)
    if len(team_players(game, park.id)) >= MAX_PER_TEAM[game.mode]:
        raise conflict("team_full", "That team is full.")
    player = Player(game_id=game.id, user_id=user.id, park_id=park.id, is_host=is_host)
    player.user = user
    db.add(player)
    game.players.append(player)
    db.flush()
    refresh_available(db, game)
    return player


# ---------------------------------------------------------------- actions

def create_game(db: Session, user: User, settings: Settings, *, name: str, mode: str,
                scenario: str = "meadow", difficulty: str = "easy",
                max_months: int | None = None, turn_hours: float | None = None) -> Game:
    name = (name or "").strip()
    if not 1 <= len(name) <= 60:
        raise invalid("bad_name", "Game name must be 1–60 characters.")
    if mode not in MODES:
        raise invalid("bad_mode", f"Mode must be one of {', '.join(MODES)}.")
    check_scenario_access(user, scenario, difficulty, mode)
    scn = SCENARIO_BY_KEY[scenario]
    months = max_months if max_months is not None else scn.months
    if not 1 <= months <= 36:
        raise invalid("bad_months", "A game lasts 1–36 months.")
    hours = turn_hours if turn_hours is not None else settings.turn_hours
    if not 0.01 <= hours <= 168:
        raise invalid("bad_turn_hours", "A turn lasts between 0.01 and 168 hours.")
    game = Game(name=name, mode=mode, scenario=scenario, difficulty=difficulty,
                invite_code=invite_code(), host_user_id=user.id, max_months=months,
                turn_hours=hours, goal_metric=scn.metric, goal_target=scn.goal_target(difficulty))
    db.add(game)
    db.flush()
    _add_player(db, game, user, is_host=True)
    if mode == "solo":
        _start(db, game)
    db.commit()
    return game


def join_game(db: Session, user: User, code: str) -> Game:
    game = db.scalar(select(Game).where(Game.invite_code == (code or "").strip().upper()))
    if game is None:
        raise not_found("game")
    if any(p.user_id == user.id for p in game.players):
        return game
    if game.mode == "solo":
        raise conflict("solo_game", "Solo games cannot be joined.")
    if game.status != "lobby":
        raise conflict("game_started", "This game has already started.")
    scn = SCENARIO_BY_KEY[game.scenario]
    if scn.clan_only and game.mode == "coop":
        host = next(p.user for p in game.players if p.is_host)
        if user.clan_id is None or user.clan_id != host.clan_id:
            raise GameError(403, "clan_only", "Only members of the host's clan can join this clan challenge.")
    _add_player(db, game, user, is_host=False)
    db.commit()
    return game


def _start(db: Session, game: Game) -> None:
    game.status = "running"
    game.month = 1
    game.deadline = utcnow() + timedelta(hours=game.turn_hours)
    if game.mode == "coop":
        # a co-op game where every player is in the same clan is a clan game
        clans = {p.user.clan_id for p in game.players}
        if len(clans) == 1 and None not in clans:
            game.parks[0].clan_id = clans.pop()
    refresh_available(db, game)


def start_game(db: Session, user: User, game: Game) -> Game:
    me = my_player(game, user)
    if not me.is_host:
        raise forbidden("Only the host can start the game.")
    if game.status != "lobby":
        raise conflict("game_started", "This game has already started.")
    need = MIN_TEAMS_TO_START[game.mode]
    if len(game.parks) < need:
        raise conflict("not_enough_teams", f"This mode needs at least {need} teams to start.")
    _start(db, game)
    db.commit()
    return game


# ---------------------------------------------------------------- views

def _last_guests(db: Session, park: ParkRecord, month: int | None) -> int:
    if not month:
        return 0
    rec = db.scalar(select(MonthResultRecord).where(
        MonthResultRecord.park_id == park.id, MonthResultRecord.month == month))
    return int(rec.result.get("guests", 0)) if rec else 0


def game_summary(game: Game) -> dict:
    scn = SCENARIO_BY_KEY.get(game.scenario)
    return {
        "id": game.id,
        "name": game.name,
        "mode": game.mode,
        "status": game.status,
        "month": game.month,
        "max_months": game.max_months,
        "players": len(game.players),
        "host": next((p.user.username for p in game.players if p.is_host), None),
        "scenario": game.scenario,
        "scenario_name": scn.name if scn else game.scenario,
        "difficulty": game.difficulty,
    }


def game_detail(db: Session, game: Game, user: User) -> dict:
    me = my_player(game, user)
    my_park = next((pk for pk in game.parks if pk.id == me.park_id), None)
    clans = {c.id: c for c in db.scalars(select(Clan).where(
        Clan.id.in_([pk.clan_id for pk in game.parks if pk.clan_id])))}
    out = game_summary(game)
    out.update({
        "invite_code": game.invite_code,
        "turn_hours": game.turn_hours,
        "deadline": game.deadline.isoformat() + "Z" if game.deadline else None,
        "players": [
            {"id": p.id, "user_id": p.user_id, "username": p.user.username, "is_host": p.is_host,
             "locked": p.locked, "park_id": p.park_id}
            for p in game.players
        ],
        "parks": [
            {"id": pk.id, "name": pk.name,
             "player_ids": [p.id for p in team_players(game, pk.id)],
             "park_value": park_value(pk.committed),
             "rating": int(pk.committed.get("rating", 500)),
             "guests_last_month": _last_guests(db, pk, game.last_result_month),
             "goal_progress": pk.goal_best if game.goal_metric == "guests" else None,
             "clan_id": pk.clan_id,
             "clan_tag": clans[pk.clan_id].tag if pk.clan_id in clans else None,
             "outcome": pk.outcome}
            for pk in game.parks
        ],
        "me": me.id,
        "my_park": me.park_id,
        "goal": {"metric": game.goal_metric, "target": game.goal_target},
        "last_result_month": game.last_result_month,
        "processing": game.processing,
        "winner_park_id": game.winner_park_id,
        "outcome": my_park.outcome if my_park else None,
        "points_awarded": me.points_awarded if game.status == "finished" else None,
        "points_so_far": me.points_awarded or 0,
    })
    return out
