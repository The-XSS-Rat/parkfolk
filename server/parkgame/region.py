"""Shared region: weather, monthly event and how the visitor pool splits
between parks. Deterministic from the seed."""
from __future__ import annotations

import random
from dataclasses import dataclass, field

# Game month 1 is April.
CAL_NAMES = ["January", "February", "March", "April", "May", "June", "July",
             "August", "September", "October", "November", "December"]
# Season attractiveness by calendar month (0 = Jan).
SEASON = [0.25, 0.3, 0.45, 0.6, 0.75, 0.9, 1.0, 1.0, 0.8, 0.6, 0.4, 0.3]
MEAN_TEMP = [3, 4, 8, 12, 16, 20, 23, 23, 19, 14, 8, 4]
RAIN_P = [0.45, 0.4, 0.38, 0.35, 0.32, 0.28, 0.25, 0.27, 0.32, 0.4, 0.45, 0.47]

EVENTS = {
    "heatwave": "Heatwave! Ice cream and drinks are in demand.",
    "festival": "A town festival brings extra visitors to the region.",
    "wet_month": "A soggy month — expect lots of rain.",
    "inspection": "Safety inspectors are visiting — rides that break down hurt your reputation more.",
}


def calendar_month(game_month: int) -> int:
    """0-based calendar month for a 1-based game month."""
    return (game_month - 1 + 3) % 12


def month_name(game_month: int) -> str:
    return CAL_NAMES[calendar_month(game_month)]


@dataclass
class DayWeather:
    temp: int
    rain: bool

    def to_dict(self) -> dict:
        return {"temp": self.temp, "rain": self.rain}


@dataclass
class RegionMonth:
    month: int
    month_name: str
    event: str | None
    weather: list[DayWeather]
    pool: list[int]  # region visitors per day
    share: dict[int, float] = field(default_factory=dict)
    daily_visitors: dict[int, list[int]] = field(default_factory=dict)


def attractiveness(p: dict) -> float:
    return max(
        0.02,
        0.1
        + p["rating"] / 1000
        + 0.05 * min(p["rides"], 10)
        + p["reputation"] / 2000
        - max(0, p["entry_price"] - 15) / 50,
    )


def park_capacity(p: dict) -> float:
    """How many guests a day a park of this size and quality can draw at most."""
    rides = min(p.get("rides", 0), 15)
    return (120 + 180 * rides) * (0.5 + p.get("rating", 500) / 1000)


def plan_month(
    seed: int,
    month: int,
    parks: list[dict],
    *,
    visitor_scale: float = 1.0,
    rain_factor: float = 1.0,
    days: int = 30,
) -> RegionMonth:
    """parks: [{park_id, rating, reputation, rides, entry_price}]"""
    rng = random.Random(seed * 1_000_003 + month)
    cm = calendar_month(month)
    event = None
    roll = rng.random()
    if roll < 0.12 and cm in (5, 6, 7):
        event = "heatwave"
    elif roll < 0.22:
        event = "festival"
    elif roll < 0.32:
        event = "wet_month"
    elif roll < 0.38:
        event = "inspection"

    rain_p = min(0.9, RAIN_P[cm] * rain_factor * (1.6 if event == "wet_month" else 1.0))
    temp_shift = 6 if event == "heatwave" else 0
    weather = []
    raining = rng.random() < rain_p
    for _ in range(days):
        # rain comes in spells
        raining = rng.random() < (0.6 if raining else rain_p * 0.7)
        temp = round(MEAN_TEMP[cm] + temp_shift + rng.gauss(0, 3) - (3 if raining else 0))
        weather.append(DayWeather(temp, raining))

    season = SEASON[cm]
    boost = 1.3 if event == "festival" else 1.0
    pool = []
    for d, w in enumerate(weather):
        weekend = d % 7 in (5, 6)
        n = (900 + 2600 * season * (1 - 0.4 * w.rain)) * boost * (1.35 if weekend else 1.0)
        n *= rng.uniform(0.9, 1.1)
        pool.append(int(n * visitor_scale))

    # more parks in the region -> more people come to the region overall
    crowd = max(1.0, 0.75 * len(parks))
    pool = [int(n * crowd) for n in pool]
    rm = RegionMonth(month, month_name(month), event, weather, pool)
    if not parks:
        return rm
    a = {p["park_id"]: attractiveness(p) for p in parks}
    if len(parks) == 1:
        pid = parks[0]["park_id"]
        rm.share[pid] = min(1.0, a[pid])
    else:
        tot = sum(v * v for v in a.values())
        rm.share = {pid: v * v / tot for pid, v in a.items()}
    for p in parks:
        pid = p["park_id"]
        scale = p.get("visitor_mult", 1.0)
        cap = park_capacity(p)
        rm.daily_visitors[pid] = [int(min(n * rm.share[pid], cap) * scale) for n in pool]
    return rm
