from parkgame.region import month_name, plan_month, park_capacity

P = lambda pid, rating=500, rides=2, price=10: {"park_id": pid, "rating": rating, "reputation": 500, "rides": rides, "entry_price": price}


def test_deterministic():
    a = plan_month(7, 3, [P(1), P(2)])
    b = plan_month(7, 3, [P(1), P(2)])
    assert a.daily_visitors == b.daily_visitors and [w.to_dict() for w in a.weather] == [w.to_dict() for w in b.weather]


def test_month_one_is_april_and_summer_busier():
    assert month_name(1) == "April" and month_name(10) == "January"
    apr = sum(plan_month(1, 1, []).pool)
    jul = sum(plan_month(1, 4, []).pool)
    assert jul > apr


def test_better_park_gets_bigger_share():
    rm = plan_month(1, 2, [P(1, rating=800, rides=6), P(2, rating=300, rides=1)])
    assert rm.share[1] > rm.share[2]
    assert abs(sum(rm.share.values()) - 1) < 1e-9


def test_expensive_entry_hurts():
    rm = plan_month(1, 2, [P(1, price=10), P(2, price=60)])
    assert rm.share[1] > rm.share[2]


def test_rain_factor_more_rain():
    dry = sum(sum(w.rain for w in plan_month(s, 2, []).weather) for s in range(20))
    wet = sum(sum(w.rain for w in plan_month(s, 2, [], rain_factor=1.8).weather) for s in range(20))
    assert wet > dry


def test_small_park_cannot_draw_whole_region():
    small = {"park_id": 1, "rating": 600, "reputation": 600, "entry_price": 10, "rides": 2}
    big = dict(small, rides=12)
    s = plan_month(3, 6, [small])
    b = plan_month(3, 6, [big])
    assert max(s.daily_visitors[1]) <= park_capacity(small)
    assert sum(b.daily_visitors[1]) > 2 * sum(s.daily_visitors[1])


def test_more_parks_grow_the_region():
    p = {"park_id": 1, "rating": 600, "reputation": 600, "entry_price": 10, "rides": 30}
    one = plan_month(3, 6, [p])
    three = plan_month(3, 6, [p, dict(p, park_id=2), dict(p, park_id=3)])
    assert sum(three.pool) > 2 * sum(one.pool)
