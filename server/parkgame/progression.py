"""Scenarios, difficulty, points and unlocks (design §5.1a)."""
from __future__ import annotations

import math
from dataclasses import dataclass

from .catalog import CATALOG, ENTRANCE, FIXED_PATHS, MAP_H, MAP_W

DIFFICULTIES = ["easy", "normal", "hard", "expert"]


@dataclass(frozen=True)
class Difficulty:
    key: str
    name: str
    start_money: int
    visitors: float
    target: float
    price_tolerance: float
    breakdowns: float
    completion_bonus: int


DIFFICULTY = {
    "easy": Difficulty("easy", "Easy", 800_000, 1.25, 0.7, 1.2, 0.7, 20),
    "normal": Difficulty("normal", "Normal", 600_000, 1.0, 1.0, 1.0, 1.0, 50),
    "hard": Difficulty("hard", "Hard", 440_000, 0.85, 1.3, 0.85, 1.5, 100),
    "expert": Difficulty("expert", "Expert", 300_000, 0.7, 1.6, 0.75, 2.0, 200),
}

STARTER_ITEMS = [
    "carousel", "spin_cups", "sky_wheel",
    "burger_stall", "drink_stall", "ice_cream", "souvenir", "toilets", "info_kiosk",
    "flower_bed", "oak_tree", "lamp_post", "bench",
]

UNLOCKS = [
    {"key": "jungle_set", "name": "Jungle scenery", "cost": 30, "items": ["palm_tree", "fern", "tiki_torch", "jungle_rock"]},
    {"key": "haunted_set", "name": "Haunted scenery", "cost": 30, "items": ["dead_tree", "gravestone", "spooky_lantern", "iron_fence"]},
    {"key": "drop_tower", "name": "Plummet Tower", "cost": 40, "items": ["drop_tower"]},
    {"key": "ghost_manor", "name": "Ghost Manor", "cost": 60, "items": ["ghost_manor"]},
    {"key": "log_splash", "name": "Log Splash", "cost": 80, "items": ["log_splash"]},
    {"key": "timber_twister", "name": "Timber Twister", "cost": 150, "items": ["timber_twister"]},
]
UNLOCK_BY_KEY = {u["key"]: u for u in UNLOCKS}
assert all(i in CATALOG for u in UNLOCKS for i in u["items"])


def _river() -> list[int]:
    t = [0] * (MAP_W * MAP_H)
    for y in range(MAP_H):
        cx = 8 + int(round(3 * math.sin(y / 5)))
        for x in range(cx, cx + 3):
            t[y * MAP_W + x] = 1
    return t


def _lake() -> list[int]:
    t = [0] * (MAP_W * MAP_H)
    for y in range(MAP_H):
        for x in range(MAP_W):
            if ((x - 29) / 7) ** 2 + ((y - 12) / 5) ** 2 <= 1:
                t[y * MAP_W + x] = 1
    return t


def _clear_entrance(t: list[int]) -> list[int]:
    for x, y in FIXED_PATHS + [ENTRANCE]:
        t[y * MAP_W + x] = 0
    return t


@dataclass(frozen=True)
class Scenario:
    key: str
    name: str
    description: str
    metric: str  # park_value | guests | rating
    target: int  # on normal
    months: int
    clan_only: bool = False
    requires: tuple[str, str] | None = None  # (scenario, min difficulty) for players
    clan_points_required: int = 0
    rain_factor: float = 1.0
    terrain_kind: str = "open"

    def terrain(self) -> list[int]:
        if self.terrain_kind == "river":
            return _clear_entrance(_river())
        if self.terrain_kind == "lake":
            return _clear_entrance(_lake())
        return [0] * (MAP_W * MAP_H)

    def goal_target(self, difficulty: str) -> int:
        tgt = self.target * DIFFICULTY[difficulty].target
        if self.metric == "rating":
            return int(min(950, round(tgt)))
        step = {"park_value": 100_000, "guests": 10_000}.get(self.metric, 10)
        return int(round(tgt / step) * step)


SCENARIOS = {
    s.key: s
    for s in [
        Scenario("meadow", "Meadow Fields", "Open green fields — the perfect first park. Reach a high park value.",
                 "park_value", 5_000_000, 12),
        Scenario("riverside", "Riverside Bend", "A winding river splits the land. Pull a big crowd in a single month.",
                 "guests", 45_000, 12, requires=("meadow", "normal"), terrain_kind="river"),
        Scenario("misty_hollow", "Misty Hollow", "A rainy valley by a lake. Keep guests happy through the drizzle.",
                 "rating", 750, 12, requires=("riverside", "normal"), rain_factor=1.8, terrain_kind="lake"),
        Scenario("festival_grounds", "Festival Grounds", "A clan-only mega challenge: build a park worth a fortune together.",
                 "park_value", 10_000_000, 12, clan_only=True, clan_points_required=100),
    ]
}


def diff_rank(d: str) -> int:
    return DIFFICULTIES.index(d)


def is_completed(completed: list[dict], scenario: str, min_difficulty: str) -> bool:
    return any(c["scenario"] == scenario and diff_rank(c["difficulty"]) >= diff_rank(min_difficulty) for c in completed)


def scenario_unlocked(scn: Scenario, completed: list[dict], clan_points: int | None) -> bool:
    """Is the scenario open (at easy) for someone with this history?"""
    if scn.clan_only:
        return clan_points is not None and clan_points >= scn.clan_points_required
    if scn.requires is None:
        return True
    return is_completed(completed, *scn.requires)


def difficulty_unlocked(scn: Scenario, difficulty: str, completed: list[dict], clan_points: int | None) -> bool:
    if not scenario_unlocked(scn, completed, clan_points):
        return False
    if difficulty == "easy":
        return True
    prev = DIFFICULTIES[diff_rank(difficulty) - 1]
    return is_completed(completed, scn.key, prev)


def items_for_unlocks(unlock_keys: set[str]) -> list[str]:
    items = list(STARTER_ITEMS)
    for u in UNLOCKS:
        if u["key"] in unlock_keys:
            items += u["items"]
    return [k for k in CATALOG if k in set(items)]  # catalog order


def monthly_points(guests: int, rating: int) -> int:
    return guests // 5000 + rating // 100


def goal_progress(metric: str, *, park_value: int, guests: int, rating: int) -> int:
    return {"park_value": park_value, "guests": guests, "rating": rating}[metric]
