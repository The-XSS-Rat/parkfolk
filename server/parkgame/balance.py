"""Balance harness: a scripted, sensible player plays whole games so the economy can be judged.

    PYTHONPATH=. .venv/bin/python -m parkgame.balance            # all difficulties, meadow
    PYTHONPATH=. .venv/bin/python -m parkgame.balance --days 10  # faster, rougher

The bot builds a spine path from the entrance, puts rides on queue-line stubs either side, shops
next to the spine, scenery around rides, hires staff for the crowd and expands when it can afford it.
It is not clever: a real player should beat it. If the bot cannot reach the easy goal, easy is too hard.
"""
from __future__ import annotations

import argparse
import copy
import time
from dataclasses import dataclass, field

from .catalog import CATALOG
from .park import ActionError, apply_actions, new_park, park_value
from .progression import DIFFICULTY, SCENARIOS, STARTER_ITEMS, items_for_unlocks
from .region import plan_month
from .sim.engine import SimParams, simulate_month

SPINE_X = 20
SPINE_TOP = 8

# (key, side, entrance row, stub length). Rows keep footprints apart vertically.
RIDE_PLAN = [
    ("carousel", "L", 33, 3),
    ("spin_cups", "R", 33, 3),
    ("sky_wheel", "L", 27, 3),
    ("drop_tower", "R", 27, 3),
    ("ghost_manor", "R", 21, 3),
    ("carousel", "L", 21, 3),
    ("log_splash", "L", 15, 4),
    ("spin_cups", "R", 15, 3),
    ("timber_twister", "L", 9, 6),
    ("sky_wheel", "R", 9, 3),
]
# Shops sit beside the spine at (x, row-1) with a one-tile path at (x, row).
SHOP_PLAN = [
    ("drink_stall", 21, 35), ("burger_stall", 19, 35), ("toilets", 21, 30), ("ice_cream", 19, 30),
    ("info_kiosk", 21, 24), ("souvenir", 19, 24), ("burger_stall", 21, 18), ("drink_stall", 19, 18),
    ("toilets", 19, 12), ("ice_cream", 21, 12),
]
SCENERY = ["flower_bed", "oak_tree", "lamp_post", "bench"]


def _ride_actions(key: str, side: str, row: int, stub: int) -> list[dict]:
    item = CATALOG[key]
    ex = SPINE_X - stub if side == "L" else SPINE_X + stub
    edx, edy = item.entrance
    x, y = ex - edx, row - edy
    stub_tiles = [[t, row] for t in (range(ex, SPINE_X) if side == "L" else range(SPINE_X + 1, ex + 1))]
    return [
        {"type": "build_path", "kind": "queue", "tiles": stub_tiles},
        {"type": "place", "key": key, "x": x, "y": y},
    ]


def _try(state: dict, actions: list[dict]) -> tuple[dict, bool]:
    try:
        return apply_actions(state, actions), True
    except ActionError:
        return state, False


@dataclass
class Bot:
    rides_done: set[int] = field(default_factory=set)
    shops_done: set[int] = field(default_factory=set)
    reserve: int = 60_000  # keep this much for wages and upkeep

    def plan(self, state: dict, last: dict | None) -> dict:
        """Return the new draft state after this month's building."""
        s = state
        if not any(s["paths"][y * s["w"] + SPINE_X] for y in range(SPINE_TOP, 30)):
            s, _ = _try(s, [{"type": "build_path", "tiles": [[SPINE_X, y] for y in range(SPINE_TOP, 36)]}])
        avail = set(s["available"])
        # rides first, as many as money allows (one shop per ride keeps guests fed)
        for i, (key, side, row, stub) in enumerate(RIDE_PLAN):
            if i in self.rides_done or key not in avail:
                continue
            if s["money"] - CATALOG[key].cost < self.reserve:
                break
            s, ok = _try(s, _ride_actions(key, side, row, stub))
            if ok:
                self.rides_done.add(i)
                # theme the ride: a ring of scenery along its stub
                for j, dx in enumerate((-1, 1)):
                    sx = SPINE_X - stub + dx if side == "L" else SPINE_X + stub + dx
                    s, _ = _try(s, [{"type": "place", "key": SCENERY[j % 4], "x": sx, "y": row + 1}])
        want_shops = min(len(SHOP_PLAN), 2 + len(self.rides_done))
        for i, (key, x, row) in enumerate(SHOP_PLAN[:want_shops]):
            if i in self.shops_done or key not in avail:
                continue
            if s["money"] - CATALOG[key].cost < self.reserve // 2:
                break
            s, ok = _try(s, [{"type": "build_path", "tiles": [[x, row]]}, {"type": "place", "key": key, "x": x, "y": row - 1}])
            if ok:
                self.shops_done.add(i)
        # a little scenery along the spine every month
        for y in range(SPINE_TOP, 36, 2):
            for x in (SPINE_X - 1, SPINE_X + 1):
                if s["money"] < self.reserve:
                    break
                s, _ = _try(s, [{"type": "place", "key": SCENERY[(x + y) % 4], "x": x, "y": y}])
        # staff sized to last month's crowd
        daily = (last or {}).get("guests", 0) / 30
        rides = len(self.rides_done)
        s, _ = _try(s, [
            {"type": "set_staff", "role": "handyman", "count": max(1, int(daily // 250) + 1)},
            {"type": "set_staff", "role": "mechanic", "count": max(1, (rides + 2) // 3)},
            {"type": "set_staff", "role": "entertainer", "count": 1 if rides >= 4 else 0},
        ])
        return s


@dataclass
class MonthRow:
    month: int
    guests: int
    income: int
    expenses: int
    money: int
    value: int
    rating: int
    rides: int


def play(scenario: str = "meadow", difficulty: str = "easy", days: int = 30, unlocks: set[str] | None = None,
         seed: int = 7) -> tuple[list[MonthRow], dict]:
    scn = SCENARIOS[scenario]
    diff = DIFFICULTY[difficulty]
    available = items_for_unlocks(unlocks or set())
    state = new_park(1, "Bot Park", terrain=scn.terrain(), available=available, start_money=diff.start_money)
    bot, rows, last = Bot(), [], None
    for month in range(1, scn.months + 1):
        state = bot.plan(state, last)
        rides = sum(1 for o in state["objects"] if CATALOG[o["key"]].kind == "ride")
        rm = plan_month(seed, month, [{"park_id": 1, "rating": state.get("rating", 500),
                                       "reputation": state.get("reputation", 500),
                                       "entry_price": state["entry_price"], "rides": rides,
                                       "visitor_mult": diff.visitors}],
                        rain_factor=scn.rain_factor, days=days)
        out = simulate_month(state, [w.to_dict() for w in rm.weather], rm.daily_visitors[1], rm.event,
                             seed * 1000 + month, params=SimParams(diff.price_tolerance, diff.breakdowns),
                             record_replays=False)
        res = out.result
        state = copy.deepcopy(out.end_state)
        state["month"] = month + 1
        state["guests_last_month"] = int(res.get("guests", 0))
        rows.append(MonthRow(month, int(res.get("guests", 0)), sum(res["income"].values()),
                             sum(res["expenses"].values()), int(state["money"]), park_value(state),
                             int(res.get("rating", 0)), rides))
        last = res
    return rows, state


def report(scenario: str, difficulty: str, days: int) -> dict:
    t = time.time()
    rows, _ = play(scenario, difficulty, days)
    scn = SCENARIOS[scenario]
    target = scn.goal_target(difficulty)
    metric = {"park_value": lambda r: r.value, "guests": lambda r: r.guests, "rating": lambda r: r.rating}[scn.metric]
    best = max(metric(r) for r in rows)
    print(f"\n{scenario} / {difficulty}  goal {scn.metric} {target:,}  ({time.time() - t:.0f}s)")
    print(" mo  guests   income  expenses    money     value  rating rides")
    for r in rows:
        print(f"{r.month:3d} {r.guests:7,d} {r.income:8,d} {r.expenses:9,d} {r.money:8,d} {r.value:9,d} {r.rating:6d} {r.rides:5d}")
    print(f"best {best:,} = {best / target:.0%} of goal")
    return {"difficulty": difficulty, "best": best, "target": target, "ratio": best / target}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scenario", default="meadow")
    ap.add_argument("--difficulty", default=None)
    ap.add_argument("--days", type=int, default=30)
    a = ap.parse_args()
    diffs = [a.difficulty] if a.difficulty else list(DIFFICULTY)
    out = [report(a.scenario, d, a.days) for d in diffs]
    print()
    for o in out:
        print(f"{o['difficulty']:7s} {o['ratio']:.0%} of goal")


if __name__ == "__main__":
    main()
