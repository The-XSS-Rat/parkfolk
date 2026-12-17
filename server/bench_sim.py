"""Benchmark: one park-month at a given daily crowd. Target < 120 s at 3,000/day.

    .venv/bin/python bench_sim.py [guests_per_day]
"""
import sys
import time

from parkgame.catalog import CATALOG
from parkgame.park import ActionError, apply_actions, new_park
from parkgame.progression import UNLOCK_BY_KEY, items_for_unlocks
from parkgame.sim.engine import simulate_month


def _try(s, act):
    try:
        return apply_actions(s, [act])
    except ActionError:
        return None


def _place_on_street(s, key, streets):
    """Place `key` so its entrance tile lands on one of the street rows."""
    it = CATALOG[key]
    ex, ey = it.entrance
    for sy in streets:
        for x in range(2, 38 - it.w):
            n = _try(s, {"type": "place", "key": key, "x": x, "y": sy - ey})
            if n:
                return n
    raise RuntimeError(f"no room for {key}")


def big_park():
    s = new_park(1, "Bench", available=items_for_unlocks(set(UNLOCK_BY_KEY)))
    s["money"] = 10**7
    s = apply_actions(s, [
        {"type": "build_path", "tiles": [[20, y] for y in range(4, 36)]},   # main spine
        {"type": "build_path", "tiles": [[x, 30] for x in range(2, 38)]},   # south street
        {"type": "build_path", "tiles": [[x, 19] for x in range(2, 38)]},   # middle street
        {"type": "build_path", "tiles": [[x, 9] for x in range(4, 36)]},    # north street
    ])
    for key in ["timber_twister", "log_splash", "ghost_manor", "sky_wheel", "drop_tower",
                "carousel", "spin_cups", "carousel"]:
        s = _place_on_street(s, key, [9, 19, 30])
    for key in ["burger_stall", "drink_stall", "ice_cream", "souvenir", "toilets", "info_kiosk",
                "burger_stall", "drink_stall", "toilets", "ice_cream", "burger_stall", "drink_stall"]:
        s = _place_on_street(s, key, [30, 19, 9])
    scen = ["oak_tree", "flower_bed", "lamp_post", "bench"]
    placed = 0
    for y in range(4, 36):
        for x in (19, 21):
            if placed < 40:
                n = _try(s, {"type": "place", "key": scen[placed % 4], "x": x, "y": y})
                if n:
                    s, placed = n, placed + 1
    return apply_actions(s, [{"type": "set_staff", "role": r, "count": c}
                             for r, c in [("handyman", 6), ("mechanic", 3), ("entertainer", 2)]])


if __name__ == "__main__":
    per_day = int(sys.argv[1]) if len(sys.argv) > 1 else 3000
    park = big_park()
    weather = [{"temp": 22, "rain": d % 5 == 0} for d in range(30)]
    t0 = time.perf_counter()
    out = simulate_month(park, weather, [per_day] * 30, None, seed=42)
    dt = time.perf_counter() - t0
    r = out.result
    print(f"{per_day}/day x 30 days = {out.guests} guests in {dt:.1f}s "
          f"| mood {r['avg_mood']:.2f} rating {r['rating']} profit {r['profit']}")
    for ride in r["rides"]:
        print(f"  {ride['key']:15} riders {ride['riders']:6} wait {ride['avg_wait']:5} reach {ride['reachable']}")
    print("  thoughts:", [(t["key"], t["count"]) for t in r["thoughts"][:6]])
    sys.exit(0 if dt < 120 else 1)
