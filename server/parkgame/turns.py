"""The turn cycle: editing drafts, locking, closing a turn, applying month results,
and ending the game with outcomes, points and completions.

All state changes to a game go through GAME_LOCK, so two browser tabs, a deadline
and the worker never interleave (single API process in M1)."""
from __future__ import annotations

import copy
import logging
import threading
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import notify
from .accounts import SCENARIO_BY_KEY
from .config import Settings
from .errors import GameError, conflict
from .games import is_clan_game, my_player, refresh_available, team_players
from .hub import Hub
from .models import Clan, Game, Job, MonthResultRecord, ParkRecord, Player, User, utcnow
from .park import ActionError, apply_actions, park_value, public_state
from .progression import DIFFICULTY, goal_progress, monthly_points
from .region import EVENTS, plan_month

log = logging.getLogger("parkgame.turns")
GAME_LOCK = threading.RLock()

EVENT_NAMES = {"heatwave": "Heatwave", "festival": "Town festival", "wet_month": "Wet month",
               "inspection": "Safety inspection", "breakdowns": "Breakdowns"}


def _require_open(game: Game) -> None:
    if game.status != "running" or game.processing:
        raise conflict("turn_closed", "This turn is closed; reload to see the new month.")


def park_view(game: Game, player: Player) -> dict:
    park = next(pk for pk in game.parks if pk.id == player.park_id)
    return public_state(park.draft, locked=player.locked)


def my_draft(db: Session, game: Game, user: User) -> dict:
    return park_view(game, my_player(game, user))


def apply_player_actions(db: Session, game: Game, user: User, actions: list[dict]) -> dict:
    with GAME_LOCK:
        db.refresh(game)
        _require_open(game)
        player = my_player(game, user)
        if player.locked:
            raise conflict("locked", "You already ended your turn.")
        park = next(pk for pk in game.parks if pk.id == player.park_id)
        db.refresh(park)
        try:
            park.draft = apply_actions(park.draft, actions)
        except ActionError as e:
            raise GameError(422, "invalid_action", e.message, index=e.index)
        db.commit()
        return park_view(game, player)


def reset_draft(db: Session, game: Game, user: User) -> dict:
    with GAME_LOCK:
        db.refresh(game)
        _require_open(game)
        player = my_player(game, user)
        if player.locked:
            raise conflict("locked", "You already ended your turn.")
        park = next(pk for pk in game.parks if pk.id == player.park_id)
        park.draft = copy.deepcopy(park.committed)
        db.commit()
        return park_view(game, player)


def end_turn(db: Session, game: Game, user: User, settings: Settings, hub: Hub) -> None:
    with GAME_LOCK:
        db.refresh(game)
        _require_open(game)
        player = my_player(game, user)
        if not player.locked:
            player.locked = True
            db.commit()
            hub.publish([p.user_id for p in game.players],
                        {"type": "turn_locked", "game_id": game.id, "player_id": player.id})
        if all(p.locked for p in game.players):
            close_turn(db, game, settings, hub)


# ---------------------------------------------------------------- closing a turn

def _region_input(game: Game, park: ParkRecord) -> dict:
    st = park.committed
    from .catalog import CATALOG

    return {
        "park_id": park.id,
        "rating": st.get("rating", 500),
        "reputation": st.get("reputation", 500),
        "entry_price": st.get("entry_price", 0),
        "rides": sum(1 for o in st.get("objects", []) if CATALOG[o["key"]].kind == "ride"),
        "visitor_mult": DIFFICULTY[game.difficulty].visitors,
    }


def close_turn(db: Session, game: Game, settings: Settings, hub: Hub) -> bool:
    """Commit locked teams' drafts, discard the rest, plan the region and queue one sim job per park.
    Returns False if the turn was not open."""
    with GAME_LOCK:
        db.refresh(game)
        if game.status != "running" or game.processing:
            return False
        for park in game.parks:
            if any(p.locked for p in team_players(game, park.id)):
                park.committed = copy.deepcopy(park.draft)
            else:
                park.draft = copy.deepcopy(park.committed)  # missed turn: draft discarded
        scn = SCENARIO_BY_KEY[game.scenario]
        seed = game.id * 7919 + 17
        rm = plan_month(seed, game.month, [_region_input(game, pk) for pk in game.parks],
                        visitor_scale=settings.visitor_scale, rain_factor=scn.rain_factor,
                        days=settings.sim_days)
        diff = DIFFICULTY[game.difficulty]
        for park in game.parks:
            db.add(Job(game_id=game.id, park_id=park.id, month=game.month, payload={
                "weather": [w.to_dict() for w in rm.weather],
                "daily_visitors": rm.daily_visitors[park.id],
                "event": rm.event,
                "share": rm.share.get(park.id, 0.0),
                "seed": (game.id * 1_000_003 + game.month) * 31 + park.id,
                "price_tolerance": diff.price_tolerance,
                "breakdowns": diff.breakdowns,
            }))
        game.processing = True
        game.deadline = None
        db.commit()
        log.info("game %s month %s closed; %s jobs queued", game.id, game.month, len(game.parks))
    if settings.inline_jobs:
        from .worker import process_jobs

        process_jobs(db, settings, hub, game_id=game.id)
    return True


def check_deadlines(db: Session, settings: Settings, hub: Hub) -> int:
    now = utcnow()
    games = db.scalars(select(Game).where(
        Game.status == "running", Game.processing.is_(False), Game.deadline < now)).all()
    n = 0
    for g in games:
        n += close_turn(db, g, settings, hub)
    return n


# ---------------------------------------------------------------- after the simulation

def _metric_value(game: Game, park: ParkRecord, result: dict, value: int) -> int:
    return goal_progress(game.goal_metric, park_value=value, guests=int(result.get("guests", 0)),
                         rating=int(result.get("rating", 0)))


def _final_score(game: Game, park: ParkRecord) -> int:
    if game.goal_metric == "guests":
        return park.goal_best
    if game.goal_metric == "rating":
        return int(park.committed.get("rating", 0))
    return park_value(park.committed)


def finish_month(db: Session, game: Game, settings: Settings, hub: Hub) -> None:
    """All parks' jobs for game.month are done: apply results and open the next turn (or end)."""
    with GAME_LOCK:
        db.refresh(game)
        month = game.month
        recs = {r.park_id: r for r in db.scalars(select(MonthResultRecord).where(
            MonthResultRecord.game_id == game.id, MonthResultRecord.month == month))}
        values: dict[int, int] = {}
        for park in game.parks:
            rec = recs.get(park.id)
            end = dict(rec.end_state) if rec else dict(park.committed)
            end["month"] = month + 1
            end["guests_last_month"] = int(rec.result.get("guests", 0)) if rec else 0
            park.committed = end
            park.draft = copy.deepcopy(end)
            values[park.id] = park_value(end)

        board = []
        tags = {c.id: c.tag for c in (db.get(Clan, pk.clan_id) for pk in game.parks if pk.clan_id) if c}
        for park in game.parks:
            rec = recs.get(park.id)
            res = rec.result if rec else {}
            prog = _metric_value(game, park, res, values[park.id])
            if game.goal_metric == "guests":
                park.goal_best = max(park.goal_best, prog)
            board.append({"park_id": park.id, "name": park.name, "park_value": values[park.id],
                          "rating": int(park.committed.get("rating", 0)), "goal_progress": prog,
                          "guests": int(res.get("guests", 0)), "clan_tag": tags.get(park.clan_id)})
        board.sort(key=lambda b: (-b["goal_progress"], b["park_id"]))

        for park in game.parks:
            rec = recs.get(park.id)
            if rec is None:
                continue
            res = dict(rec.result)
            members = team_players(game, park.id)
            pts = monthly_points(int(res.get("guests", 0)), int(res.get("rating", 0)))
            for p in members:
                p.user.points += pts
                p.points_awarded = (p.points_awarded or 0) + pts
            if is_clan_game(game, park):
                clan = db.get(Clan, park.clan_id)
                if clan:
                    clan.points += pts
            res.update({
                "month": month,
                "park_value": values[park.id],
                "leaderboard": board,
                "points_earned": pts,
                "goal_progress": next(b["goal_progress"] for b in board if b["park_id"] == park.id),
                "goal": {"metric": game.goal_metric, "target": game.goal_target},
            })
            rec.result = res

        game.last_result_month = month
        game.processing = False
        for p in game.players:
            p.locked = False
        finished = month >= game.max_months
        if finished:
            _end_game(db, game)
        else:
            game.month = month + 1
            game.deadline = utcnow() + timedelta(hours=game.turn_hours)
            refresh_available(db, game)

        for p in game.players:
            if finished:
                park = next(pk for pk in game.parks if pk.id == p.park_id)
                notify.send(db, p.user, f"{game.name}: game over — you {park.outcome}",
                            f"The final month is in. Your team {park.outcome}. "
                            f"You earned {p.points_awarded or 0} points.")
            else:
                notify.send(db, p.user, f"{game.name}: month {month} results are ready",
                            f"Your park's results for month {month} are in. Month {month + 1} is open "
                            f"until {game.deadline:%Y-%m-%d %H:%M} UTC.")
        db.commit()
        uids = [p.user_id for p in game.players]
    hub.publish(uids, {"type": "month_ready", "game_id": game.id, "month": month})
    if finished:
        hub.publish(uids, {"type": "game_over", "game_id": game.id})


def _reached(game: Game, park: ParkRecord) -> bool:
    return _final_score(game, park) >= game.goal_target


def _end_game(db: Session, game: Game) -> None:
    game.status = "finished"
    game.deadline = None
    reached = {pk.id: _reached(game, pk) for pk in game.parks}
    if game.mode in ("solo", "coop"):
        park = game.parks[0]
        park.outcome = "won" if reached[park.id] else "lost"
        game.winner_park_id = park.id if reached[park.id] else None
    else:
        best = max(game.parks, key=lambda pk: (_final_score(game, pk), -pk.id))
        game.winner_park_id = best.id
        for pk in game.parks:
            pk.outcome = "won" if pk.id == best.id else "lost"

    bonus = DIFFICULTY[game.difficulty].completion_bonus
    for park in game.parks:
        if not reached[park.id]:
            continue
        entry = {"scenario": game.scenario, "difficulty": game.difficulty, "mode": game.mode}
        for p in team_players(game, park.id):
            done = list(p.user.completed or [])
            if entry not in done:
                p.user.completed = done + [entry]
            p.user.points += bonus
            p.points_awarded = (p.points_awarded or 0) + bonus
        if is_clan_game(game, park):
            clan = db.get(Clan, park.clan_id)
            if clan:
                centry = {"scenario": game.scenario, "difficulty": game.difficulty}
                cdone = list(clan.completed or [])
                if centry not in cdone:
                    clan.completed = cdone + [centry]
                clan.points += bonus
    for p in game.players:
        if p.points_awarded is None:
            p.points_awarded = 0


def month_result(db: Session, game: Game, user: User, month: int, park_id: int | None = None) -> dict:
    me = my_player(game, user)
    pid = park_id or me.park_id
    rec = db.scalar(select(MonthResultRecord).where(
        MonthResultRecord.park_id == pid, MonthResultRecord.month == month))
    if rec is None or (game.last_result_month or 0) < month:
        raise GameError(404, "not_found", "No results for that month yet.")
    return rec.result


def region_event(key: str | None) -> list[dict]:
    if not key:
        return []
    return [{"key": key, "name": EVENT_NAMES.get(key, key.replace("_", " ").title()),
             "text": EVENTS.get(key, "")}]
