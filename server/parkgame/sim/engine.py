"""Month simulation: every guest of every day, tick by tick (1 tick = 1 minute,
09:00-21:00). Guests are numpy arrays; movement follows precomputed flow fields.

simulate_month(...) is pure: same inputs and seed -> same output.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from ..catalog import CATALOG, GUEST_RUNNING_COST, LOAN_INTEREST, SHOP_STOCK_SHARE, STAFF_WAGES
from .grid import INF, build_grid
from .thoughts import BIT, KEYS, THOUGHTS

TICKS = 720
WAIT, WALK, INSIDE, LEFT = 0, 1, 2, 3
REPLAY_GUESTS = 80
GUEST_COLORS = [0xE85D4A, 0x4A90E2, 0xF5C542, 0x7ED321, 0xBD10E0, 0xF58A07, 0x50E3C2, 0xFF6FB5, 0x8B572A, 0xFFFFFF]


@dataclass
class SimParams:
    price_tolerance: float = 1.0
    breakdowns: float = 1.0


@dataclass
class SimOutput:
    result: dict
    replays: list[dict]
    end_state: dict
    guests: int
    avg_mood: float = 0.0
    breakdown_count: int = 0
    extra: dict = field(default_factory=dict)


def simulate_month(
    park: dict,
    weather: list[dict],
    daily_visitors: list[int],
    event: str | None,
    seed: int,
    days: int | None = None,
    params: SimParams | None = None,
    record_replays: bool = True,
) -> SimOutput:
    params = params or SimParams()
    days = days if days is not None else len(daily_visitors)
    rng = np.random.default_rng(seed)
    g = build_grid(park)
    N, D = g.w * g.h, len(g.dests)
    EXIT = D - 1
    objs = {o["id"]: o for o in park["objects"]}

    # --- per-destination constants -------------------------------------------------
    kind_ride = np.array([d.kind == "ride" for d in g.dests])
    kind_shop = np.array([d.kind == "shop" for d in g.dests])
    sells = [CATALOG[d.key].sells if d.key else None for d in g.dests]
    is_food = np.array([s == "food" for s in sells])
    is_drink = np.array([s == "drink" for s in sells])
    is_icecream = np.array([d.key == "ice_cream" for d in g.dests])
    is_toilet = np.array([s == "toilet" for s in sells])
    is_souvenir = np.array([s == "souvenir" for s in sells])
    is_map = np.array([s == "map" for s in sells])
    exc = np.array([CATALOG[d.key].excitement if d.key else 0 for d in g.dests], dtype=np.float32)
    inten = np.array([CATALOG[d.key].intensity if d.key else 0 for d in g.dests], dtype=np.float32)
    indoor = np.array([CATALOG[d.key].indoor if d.key else False for d in g.dests])
    price = np.array([objs[d.obj_id]["price"] if d.obj_id else 0 for d in g.dests], dtype=np.float32)
    cap = np.array([CATALOG[d.key].capacity if d.key else 0 for d in g.dests], dtype=np.float32)
    cycle = np.array([max(1, CATALOG[d.key].cycle_min) if d.key else 1 for d in g.dests], dtype=np.float32)
    thr = np.where(kind_ride, cap / cycle, 1.5)  # guests served per tick
    service = np.where(kind_ride, cycle, np.where(is_toilet, 3, 2)).astype(np.int32)
    maxq = np.where(kind_ride, cap + 10 + 6 * g.queue_tiles, 12).astype(np.int32)
    qbonus = np.minimum(1.0, g.queue_tiles / 6.0)
    fair_base = np.where(
        kind_ride,
        1 + 4 * exc,
        np.array([max(1.0, CATALOG[d.key].default_price * 1.6) if d.key else 1 for d in g.dests]),
    ).astype(np.float32) * params.price_tolerance
    reachable_from_entrance = g.dist[:, g.entrance] < INF
    reachable_food = bool((reachable_from_entrance & is_food).any())
    reachable_drink = bool((reachable_from_entrance & is_drink).any())
    reachable_toilet = bool((reachable_from_entrance & is_toilet).any())

    n_rides = int(kind_ride.sum())
    staff = park["staff"]
    mech_cov = min(1.0, staff.get("mechanic", 0) / max(1.0, n_rides / 4)) if n_rides else 1.0
    p_break = 0.002 * params.breakdowns * (1 - 0.85 * mech_cov) / cycle  # per tick
    fix_ticks = 20 if staff.get("mechanic", 0) > 0 else 60
    kiosks = int((is_map & reachable_from_entrance).sum())
    signage = min(1.0, 0.5 * kiosks)
    extent = min(1.0, g.path_tiles / 400)
    p_lost = 0.03 * extent * (1 - signage)
    handy_per_hour = staff.get("handyman", 0) * 40.0
    entertainers = staff.get("entertainer", 0)

    # --- accumulators ---------------------------------------------------------------
    crowd_sum = np.zeros((12, N), dtype=np.float64)
    mood_sum = np.zeros(N, dtype=np.float64)
    mood_cnt = np.zeros(N, dtype=np.float64)
    litter = np.zeros(N, dtype=np.float32)
    riders = np.zeros(D, dtype=np.int64)
    d_income = np.zeros(D, dtype=np.float64)
    turned_away = np.zeros(D, dtype=np.int64)  # guests who found the queue full
    wait_sum = np.zeros(D, dtype=np.float64)
    breakdowns = np.zeros(D, dtype=np.int64)
    thought_counts = {k: 0 for k in KEYS}
    entry_income = 0.0
    total_guests = 0
    final_moods: list[np.ndarray] = []
    too_expensive_guests = 0
    replays: list[dict] = []
    broken_until = np.full(D, -1, dtype=np.int64)  # absolute tick
    clean_samples: list[float] = []

    for day in range(days):
        w = weather[day] if day < len(weather) else {"temp": 18, "rain": False}
        raining, temp = bool(w["rain"]), float(w["temp"])
        n = int(min(daily_visitors[day] if day < len(daily_visitors) else 0, 20000))
        total_guests += n
        # guest arrays
        arrive = np.minimum((rng.beta(2, 5, n) * 600).astype(np.int32), 600)
        state = np.full(n, WAIT, dtype=np.int8)
        pos = np.full(n, g.entrance, dtype=np.int32)
        goal = np.full(n, -1, dtype=np.int32)
        timer = np.zeros(n, dtype=np.int32)
        mood = np.clip(rng.normal(0.6, 0.1, n), 0.2, 0.95).astype(np.float32)
        hunger = rng.uniform(0.0, 0.35, n).astype(np.float32)
        thirst = rng.uniform(0.0, 0.35, n).astype(np.float32)
        toilet = rng.uniform(0.0, 0.25, n).astype(np.float32)
        cash = rng.uniform(25, 90, n).astype(np.float32)
        tol = rng.uniform(0.2, 1.0, n).astype(np.float32)
        ptol = rng.uniform(0.7, 1.3, n).astype(np.float32)
        stay_until = arrive + rng.integers(150, 480, n)
        lost = np.zeros(n, dtype=np.int32)
        trash = np.zeros(n, dtype=np.int32)
        tmask = np.zeros(n, dtype=np.int64)
        visits = np.zeros((n, D), dtype=np.float32)
        fin_mood = np.full(n, np.nan, dtype=np.float32)

        # entry ticket
        entry_fair = 20 * params.price_tolerance * ptol
        pricey = park["entry_price"] > entry_fair
        mood[pricey] -= 0.08
        cash -= park["entry_price"]
        entry_income += float(park["entry_price"]) * n

        sample = rng.choice(n, size=min(REPLAY_GUESTS, n), replace=False) if (record_replays and n) else np.zeros(0, dtype=np.int64)
        rec = np.full((len(sample), TICKS), -2, dtype=np.int32)
        qcount = np.zeros(D, dtype=np.int64)
        did_think = np.zeros(n, dtype=bool)

        def think(idx: np.ndarray, key: str) -> None:
            if idx.size == 0:
                return
            bit = BIT[key]
            new = idx[(tmask[idx] & bit) == 0]
            tmask[new] |= bit
            thought_counts[key] += int(new.size)

        def think_some(idx: np.ndarray, key: str, p: float = 0.03) -> None:
            """For lasting conditions: the longer a guest is exposed, the likelier the thought."""
            if idx.size:
                think(idx[rng.random(idx.size) < p], key)

        if pricey.any():
            think(np.nonzero(pricey)[0], "entry_expensive")

        for t in range(TICKS):
            abs_t = day * TICKS + t
            broken = broken_until > abs_t
            # arrivals
            arr = np.nonzero((state == WAIT) & (arrive == t))[0]
            state[arr] = WALK
            active = (state == WALK) | (state == INSIDE)
            # needs
            hunger[active] += 0.0018
            thirst[active] += 0.0013 * (1 + max(0.0, temp - 20) / 10)
            toilet[active] += 0.0009

            # inside rides / shops
            ins = np.nonzero(state == INSIDE)[0]
            if ins.size:
                gi = goal[ins]
                run = ~broken[gi]
                timer[ins[run]] -= 1
                done = ins[timer[ins] <= 0]
                if done.size:
                    gd = goal[done]
                    np.subtract.at(qcount, gd, 1)
                    r = kind_ride[gd]
                    if r.any():
                        dr, gdr = done[r], gd[r]
                        over = np.maximum(0, inten[gdr] - tol[dr])
                        mood[dr] += 0.08 + 0.15 * exc[gdr] - 0.35 * over
                        think(dr[(exc[gdr] > 0.6) & (over < 0.1)], "great_ride")
                        thirst[dr] += 0.05
                    f = is_food[gd]
                    hunger[done[f]] = np.maximum(0, hunger[done[f]] - 0.7)
                    dk = is_drink[gd]
                    thirst[done[dk]] = np.maximum(0, thirst[done[dk]] - 0.7)
                    toilet[done[f | dk]] += 0.1
                    trash[done[f | dk]] = rng.integers(10, 60, int((f | dk).sum()))
                    tt = is_toilet[gd]
                    toilet[done[tt]] = 0
                    mood[done[kind_shop[gd]]] += 0.03
                    mood[done[is_souvenir[gd]]] += 0.05
                    state[done] = WALK
                    goal[done] = -1

            # walking
            walking = state == WALK
            lw = np.nonzero(walking & (lost > 0))[0]
            if lw.size:
                k = rng.integers(0, 4, lw.size)
                cand = g.nb[pos[lw], k]
                ok = cand >= 0
                pos[lw[ok]] = cand[ok]
                lost[lw] -= 1
            mv = np.nonzero(walking & (lost == 0) & (goal >= 0))[0]
            if mv.size:
                gm = goal[mv]
                stuck = g.dist[gm, pos[mv]] >= INF
                goal[mv[stuck]] = -1
                mv = mv[~stuck]
                gm = goal[mv]
                p1 = g.nxt[gm, pos[mv]]  # guests walk two tiles a minute
                pos[mv] = np.where(g.dist[gm, p1] == 0, p1, g.nxt[gm, p1])
                arrived = mv[g.dist[gm, pos[mv]] == 0]
                if arrived.size:
                    ga = goal[arrived]
                    ex = arrived[ga == EXIT]
                    state[ex] = LEFT
                    fin_mood[ex] = mood[ex]
                    att = arrived[ga != EXIT]
                    if att.size:
                        ga = goal[att]
                        brk = broken[ga]
                        think(att[brk], "ride_broken")
                        mood[att[brk]] -= 0.02
                        full = ~brk & (qcount[ga] >= maxq[ga])
                        think(att[full], "queue_full")
                        np.add.at(turned_away, ga[full], 1)
                        mood[att[full]] -= 0.03
                        fair = fair_base[ga] * ptol[att]
                        exp = ~brk & ~full & ((price[ga] > fair * 1.5) | (price[ga] > cash[att]))
                        think(att[exp], "too_expensive")
                        mood[att[exp]] -= 0.02
                        rej = brk | full | exp
                        visits[att[rej], ga[rej]] += 1.0
                        goal[att[rej]] = -1
                        ok_i = att[~rej]
                        if ok_i.size:
                            # join in arrival order so queue counts stay right
                            for i in ok_i.tolist():
                                d = goal[i]
                                wt = int(math.ceil(qcount[d] / thr[d]))
                                timer[i] = wt + service[d]
                                qcount[d] += 1
                                wait_sum[d] += wt
                                mood[i] -= wt * 0.0015 * (1 - 0.5 * qbonus[d])
                                if wt > 45:
                                    think(np.array([i]), "queue_too_long")
                            go = goal[ok_i]
                            cash[ok_i] -= price[go]
                            np.add.at(d_income, go, price[go])
                            np.add.at(riders, go, 1)
                            visits[ok_i, go] += 1.0
                            state[ok_i] = INSIDE

            # choose next destination
            ch = np.nonzero((state == WALK) & (goal < 0) & (lost == 0))[0]
            if ch.size:
                leave = (t >= stay_until[ch]) | (mood[ch] < 0.15) | (cash[ch] < 1) | (t >= TICKS - 30)
                stay = ch[~leave]
                goal[ch[leave]] = EXIT
                if stay.size and D > 1:
                    dd = g.dist[:-1, pos[stay]].T.astype(np.float32)  # k x (D-1)
                    reach = dd < INF
                    hu, th, to = hunger[stay, None], thirst[stay, None], toilet[stay, None]
                    ice = 1.5 if temp > 25 or event == "heatwave" else 1.0
                    base = (
                        kind_ride[:-1] * (0.9 + 1.2 * exc[:-1] - 2.0 * np.maximum(0, inten[:-1] - tol[stay, None]))
                        + is_food[:-1] * (2.5 * hu - 0.3)
                        + is_drink[:-1] * (2.5 * th - 0.3) * np.where(is_icecream[:-1], ice, 1.0)
                        + is_toilet[:-1] * (3.0 * to - 0.5)
                        + is_souvenir[:-1] * (0.9 if raining else 0.25)
                        + is_map[:-1] * 0.05
                        - 0.6 * visits[stay, :-1]
                    )
                    noise = rng.gumbel(0, 0.3, base.shape).astype(np.float32)
                    want = base + noise
                    # wanted something they can't reach?
                    top = np.argmax(want, axis=1)
                    unreach_top = ~reach[np.arange(stay.size), top] & kind_ride[:-1][top]
                    think(stay[unreach_top], "cant_reach")
                    fair = fair_base[None, :-1] * ptol[stay, None]
                    pricepen = 1.5 * np.maximum(0, price[None, :-1] - 0.6 * fair) / fair
                    # count guests already walking there too, or crowds all pick the same queue
                    heading = goal[(state == WALK) & (goal >= 0) & (goal != EXIT)]
                    expect_q = qcount[:-1] + np.bincount(heading, minlength=D)[:-1]
                    waitpen = np.ceil(expect_q[None, :] / thr[None, :-1]) / 60.0
                    rainpen = (0.8 if raining else 0.0) * (~indoor[None, :-1])
                    u = want - 0.015 * np.where(reach, dd, 0) - pricepen - waitpen - rainpen
                    u = np.where(reach & ~broken[None, :-1], u, -np.inf)
                    best = np.argmax(u, axis=1)
                    bu = u[np.arange(stay.size), best]
                    go_home = bu < 0.1
                    bored = stay[go_home]
                    few = bored[(visits[bored, :-1] * kind_ride[None, :-1]).sum(axis=1) < 2]
                    think(few, "nothing_to_do")
                    goal[bored] = EXIT
                    mood[few] -= 0.15
                    go = stay[~go_home]
                    goal[go] = best[~go_home]
                    lo = go[rng.random(go.size) < p_lost]
                    lost[lo] = rng.integers(15, 40, lo.size)
                    think(lo, "lost")
                elif stay.size:
                    goal[stay] = EXIT
                    think(stay, "nothing_to_do")
                    mood[stay] -= 0.15

            # mood from surroundings while walking
            wk = np.nonzero(state == WALK)[0]
            if wk.size:
                p = pos[wk]
                cnt = np.bincount(p, minlength=N)
                tb = g.theme_bonus[p]
                mood[wk] += 0.004 * tb + 0.001 * g.rest[p] + 0.0006 * min(1.0, entertainers * 300 / max(1, n))
                think_some(wk[tb > 0.3], "scenery_great")
                crowded = cnt[p] > 8
                mood[wk[crowded]] -= 0.003
                think_some(wk[crowded], "crowded")
                lit = litter[p]
                mood[wk] -= 0.002 * np.minimum(1.0, lit / 4)
                think_some(wk[lit > 4], "dirty")
                if raining:
                    mood[wk] -= 0.002
                    think_some(wk, "rain")
                # unmet needs
                if not reachable_food:
                    think(wk[hunger[wk] > 0.5], "hungry_no_food")
                if not reachable_drink:
                    think(wk[thirst[wk] > 0.7], "thirsty_no_drink")
                if not reachable_toilet:
                    think(wk[toilet[wk] > 0.8], "need_toilet")
                mood[wk[hunger[wk] > 0.85]] -= 0.002
                mood[wk[thirst[wk] > 0.85]] -= 0.002
                mood[wk[toilet[wk] > 0.9]] -= 0.003
                # litter
                tr = wk[trash[wk] > 0]
                trash[tr] -= 1
                drop = tr[trash[tr] == 0]
                if drop.size:
                    np.add.at(litter, pos[drop], 1.0)
                mood_sum += np.bincount(p, weights=mood[wk], minlength=N)
                mood_cnt += cnt
            np.clip(mood, 0, 1, out=mood)

            # handymen sweep every hour
            if t % 60 == 59:
                tot = float(litter.sum())
                if tot > 0 and handy_per_hour > 0:
                    litter *= max(0.0, 1 - handy_per_hour / tot)
                clean_samples.append(float(litter[g.walk].mean()) if g.path_tiles else 0.0)

            # breakdowns
            if n_rides:
                running = kind_ride & ~broken & (qcount > 0)
                roll = rng.random(D) < p_break
                bk = np.nonzero(running & roll)[0]
                if bk.size:
                    broken_until[bk] = abs_t + fix_ticks
                    breakdowns[bk] += 1

            # heat maps (walking + queueing)
            act = (state == WALK) | (state == INSIDE)
            row = crowd_sum[t // 60]
            for tile in pos[act].tolist():
                row[tile] += 1

            if len(sample):
                st = state[sample]
                rec[:, t] = np.where(st == WALK, pos[sample], np.where(st == INSIDE, -1, -2))

        # end of day: everyone still in leaves
        still = np.isnan(fin_mood) & (state != WAIT)
        fin_mood[still] = mood[still]
        final_moods.append(fin_mood[~np.isnan(fin_mood)])
        too_expensive_guests += int(((tmask & BIT["too_expensive"]) != 0).sum())

        if len(sample):
            guests = []
            for j, gi in enumerate(sample.tolist()):
                row = rec[j]
                start = int(arrive[gi])
                seg = row[start:]
                end = np.nonzero(seg == -2)[0]
                seg = seg[: end[0]] if end.size else seg
                guests.append({"color": GUEST_COLORS[gi % len(GUEST_COLORS)], "start": start, "path": seg.tolist()})
            replays.append({"day": day + 1, "ticks": TICKS, "guests": guests})

    # --- month totals ---------------------------------------------------------------
    moods = np.concatenate(final_moods) if final_moods else np.zeros(0)
    avg_mood = float(moods.mean()) if moods.size else 0.0
    avg_litter = float(np.mean(clean_samples)) if clean_samples else 0.0
    clean = 1 - min(1.0, avg_litter / 3)
    ride_keys = {d.key for d in g.dests if d.kind == "ride" and reachable_from_entrance[g.dests.index(d)]}
    shop_kinds = {CATALOG[d.key].sells for d in g.dests if d.kind == "shop"}
    variety = 0.7 * min(1.0, len(ride_keys) / 6) + 0.3 * min(1.0, len(shop_kinds) / 4)
    rides_per_guest = float(riders[kind_ride].sum()) / max(1, total_guests)
    value = (1 - min(1.0, too_expensive_guests / max(1, total_guests) * 3)) * min(1.0, rides_per_guest / 2)
    if total_guests == 0:
        rating = int(park.get("rating", 500) * 0.9)
    else:
        rating = int(round(1000 * (0.45 * avg_mood + 0.2 * clean + 0.2 * variety + 0.15 * value)))

    month_frac = min(1.0, days / 30)  # shorter test months pay a matching share of fixed costs
    upkeep = month_frac * sum(CATALOG[o["key"]].upkeep for o in park["objects"])
    wages = month_frac * sum(STAFF_WAGES[r] * c for r, c in staff.items())
    interest = int(round(month_frac * park["loan"] * LOAN_INTEREST))
    ride_income = float(d_income[kind_ride].sum())
    shop_income = float(d_income[kind_shop].sum())
    income = {"entry": int(entry_income), "rides": int(ride_income), "shops": int(shop_income)}
    # running costs grow with the crowd: cleaning, power, ticket staff
    upkeep += GUEST_RUNNING_COST * total_guests
    expenses = {"upkeep": int(upkeep), "wages": int(wages), "interest": interest,
                "stock": int(shop_income * SHOP_STOCK_SHARE)}
    profit = sum(income.values()) - sum(expenses.values())

    rep = park.get("reputation", 500)
    rep = 0.7 * rep + 0.3 * rating
    total_breaks = int(breakdowns.sum())
    if event == "inspection":
        rep -= 15 * total_breaks
    rep = int(max(0, min(1000, rep)))

    events = []
    if total_breaks:
        events.append({"key": "breakdowns", "text": ("A ride broke down once this month." if total_breaks == 1
                                                    else f"Rides broke down {total_breaks} times this month.")})

    rides_out = []
    for d, dest in enumerate(g.dests[:-1]):
        rides_out.append({
            "id": dest.obj_id,
            "key": dest.key,
            "name": CATALOG[dest.key].name,
            "kind": dest.kind,
            "riders": int(riders[d]),
            "income": int(d_income[d]),
            "breakdowns": int(breakdowns[d]),
            "avg_wait": round(float(wait_sum[d] / riders[d]), 1) if riders[d] else 0.0,
            "reachable": bool(reachable_from_entrance[d]),
            "queue_capacity": int(maxq[d]),
            "turned_away": int(turned_away[d]),
        })

    norm = max(1, days) * 60
    mood_heat = np.where(mood_cnt > 0, mood_sum / np.maximum(mood_cnt, 1), -1)
    thoughts = sorted(
        ({"key": k, "count": c, "text": THOUGHTS[k]} for k, c in thought_counts.items() if c),
        key=lambda x: -x["count"],
    )

    end_state = dict(park)
    end_state["money"] = int(park["money"] + profit)
    end_state["rating"] = rating
    end_state["reputation"] = rep

    result = {
        "guests": total_guests,
        "avg_mood": round(avg_mood, 3),
        "income": income,
        "expenses": expenses,
        "profit": int(profit),
        "money": end_state["money"],
        "rating": rating,
        "rating_parts": {
            "mood": round(avg_mood, 3), "clean": round(clean, 3),
            "variety": round(variety, 3), "value": round(value, 3),
        },
        "reputation": rep,
        "weather": [{"temp": int(x["temp"]), "rain": bool(x["rain"])} for x in weather[:days]],
        "events": events,
        "thoughts": thoughts,
        "rides": rides_out,
        "heat": {
            "crowd": np.round(crowd_sum / norm, 2).tolist(),
            "litter": np.round(litter, 1).tolist(),
            "mood": np.round(mood_heat, 2).tolist(),
        },
    }
    return SimOutput(result, replays, end_state, total_guests, avg_mood, total_breaks)
