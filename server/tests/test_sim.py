import time

import pytest

from parkgame.park import apply_actions, new_park
from parkgame.sim.engine import simulate_month

DRY = [{"temp": 20, "rain": False}] * 30
WET = [{"temp": 14, "rain": True}] * 30


def path_line(x, y0, y1):
    return [[x, y] for y in range(y0, y1 + 1)]


def base_park(extra=()):
    """Spine path from the entrance up to y=12 with a carousel at the top."""
    s = new_park(1, "Test")
    s["money"] = 10**6
    acts = [
        {"type": "build_path", "tiles": path_line(20, 12, 35)},
        {"type": "place", "key": "carousel", "x": 19, "y": 9},  # entrance (20,12)
        {"type": "place", "key": "burger_stall", "x": 21, "y": 30},  # entrance (21,31)
        {"type": "build_path", "tiles": [[21, 31]]},
        *extra,
    ]
    return apply_actions(s, acts)


def run(park, weather=DRY, visitors=150, days=3, seed=1):
    return simulate_month(park, weather[:days], [visitors] * days, None, seed, days=days)


def thought(out, key):
    return next((t["count"] for t in out.result["thoughts"] if t["key"] == key), 0)


def test_empty_park_runs():
    out = run(new_park(1, "Empty"), visitors=100)
    assert out.guests == 300
    assert out.result["rides"] == []
    assert thought(out, "nothing_to_do") > 0
    assert out.result["rating"] < 600


def test_zero_visitors():
    out = run(base_park(), visitors=0)
    assert out.guests == 0 and out.result["profit"] < 0


def test_connected_ride_gets_riders():
    out = run(base_park())
    car = next(r for r in out.result["rides"] if r["key"] == "carousel")
    assert car["reachable"] and car["riders"] > 50
    assert out.result["income"]["rides"] > 0 and out.result["income"]["entry"] == 10 * 450


def test_unreachable_ride_gives_cant_reach():
    park = base_park([{"type": "place", "key": "spin_cups", "x": 3, "y": 3}])
    out = run(park)
    cups = next(r for r in out.result["rides"] if r["key"] == "spin_cups")
    assert cups["riders"] == 0 and not cups["reachable"]
    assert thought(out, "cant_reach") > 0


def test_theming_raises_mood():
    plain = base_park()
    scenery = []
    for y in range(13, 34, 2):
        scenery += [{"type": "place", "key": "oak_tree", "x": 19, "y": y},
                    {"type": "place", "key": "flower_bed", "x": 22, "y": y}]
    themed = apply_actions(plain, scenery)
    a, b = run(plain), run(themed)
    assert b.avg_mood > a.avg_mood + 0.02
    assert thought(b, "scenery_great") > thought(a, "scenery_great")


def test_coherent_theme_beats_mixed():
    jungle = [{"type": "place", "key": k, "x": 19 if i % 2 else 21, "y": 14 + i}
              for i, k in enumerate(["palm_tree", "fern", "tiki_torch", "jungle_rock"] * 3)]
    mixed = [{"type": "place", "key": k, "x": 19 if i % 2 else 21, "y": 14 + i}
             for i, k in enumerate(["palm_tree", "gravestone", "tiki_torch", "spooky_lantern"] * 3)]
    a, b = run(base_park(jungle)), run(base_park(mixed))
    assert a.avg_mood > b.avg_mood


def test_rain_lowers_mood():
    a, b = run(base_park(), DRY), run(base_park(), WET)
    assert b.avg_mood < a.avg_mood
    assert thought(b, "rain") > 0 and thought(a, "rain") == 0


def test_deterministic():
    a, b = run(base_park(), seed=9), run(base_park(), seed=9)
    assert a.result == b.result and a.replays == b.replays


def test_queue_tiles_raise_capacity():
    park = base_park([
        {"type": "remove_path", "tiles": [[20, 12], [20, 13], [20, 14]]},
        {"type": "build_path", "kind": "queue", "tiles": [[20, 12], [20, 13], [20, 14]]},
    ])
    out = run(park)
    car = next(r for r in out.result["rides"] if r["key"] == "carousel")
    assert car["queue_capacity"] == 16 + 10 + 6 * 3 and car["riders"] > 0


def test_replay_and_heat_shapes():
    out = run(base_park())
    assert len(out.replays) == 3
    r = out.replays[0]
    assert r["ticks"] == 720 and 0 < len(r["guests"]) <= 80
    g = r["guests"][0]
    assert g["path"][0] == 39 * 40 + 20  # starts at the entrance
    heat = out.result["heat"]
    assert len(heat["crowd"]) == 12 and len(heat["crowd"][0]) == 1600
    assert len(heat["litter"]) == 1600 and len(heat["mood"]) == 1600


MORE_RIDES = [
    {"type": "place", "key": "spin_cups", "x": 21, "y": 20},  # entrance (22,23)
    {"type": "build_path", "tiles": [[21, 23], [22, 23]]},
    {"type": "place", "key": "sky_wheel", "x": 16, "y": 22},  # entrance (18,26)
    {"type": "build_path", "tiles": [[18, 26], [19, 26]]},
]


def test_no_food_thought():
    park = apply_actions(base_park(MORE_RIDES), [{"type": "remove", "id": "o2"}])
    out = run(park, days=3)
    assert thought(out, "hungry_no_food") > 0


def test_handymen_keep_it_clean():
    dirty = run(base_park(), visitors=400)
    clean_park = apply_actions(base_park(), [{"type": "set_staff", "role": "handyman", "count": 4}])
    clean = run(clean_park, visitors=400)
    assert clean.result["rating_parts"]["clean"] >= dirty.result["rating_parts"]["clean"]
    assert sum(clean.result["heat"]["litter"]) < sum(dirty.result["heat"]["litter"])


def test_more_rides_keep_guests_longer_and_happier():
    a, b = run(base_park()), run(base_park(MORE_RIDES))
    ra = sum(r["riders"] for r in a.result["rides"])
    rb = sum(r["riders"] for r in b.result["rides"])
    assert rb > ra * 1.5
    assert b.result["rating"] > a.result["rating"]


def _queue_park(tiles):
    extra = []
    if tiles:
        q = path_line(20, 12, 11 + tiles)
        extra = [{"type": "remove_path", "tiles": q}, {"type": "build_path", "kind": "queue", "tiles": q}]
    return base_park(extra)


def test_full_queue_turns_guests_away_and_says_so():
    out = run(_queue_park(0), visitors=600)
    car = next(r for r in out.result["rides"] if r["key"] == "carousel")
    assert car["turned_away"] > 0
    assert thought(out, "queue_full") > 0


def test_queue_lines_cut_turned_away():
    short = next(r for r in run(_queue_park(0), visitors=600).result["rides"] if r["key"] == "carousel")
    long = next(r for r in run(_queue_park(8), visitors=600).result["rides"] if r["key"] == "carousel")
    assert long["turned_away"] < short["turned_away"] / 2
    assert long["riders"] >= short["riders"]


def test_quiet_park_turns_nobody_away():
    out = run(_queue_park(0), visitors=150)
    assert all(r["turned_away"] == 0 for r in out.result["rides"])
    assert thought(out, "queue_full") == 0
