"""The turn cycle: drafts, locking, closing, results, replays, game end, points and pushes."""
from datetime import timedelta

from helpers import code_of, ok, path_line

from parkgame.models import Game, Outbox, User, utcnow
from parkgame.turns import check_deadlines

BUILD = [
    {"type": "build_path", "tiles": path_line(20, 12, 35)},
    {"type": "place", "key": "carousel", "x": 19, "y": 9},
    {"type": "place", "key": "burger_stall", "x": 21, "y": 30},
    {"type": "build_path", "tiles": [[21, 31]]},
]


def solo(c, **kw):
    return ok(c.post("/api/games", json={"name": "Solo", "mode": "solo", **kw}))


def vs(alice, bob, **kw):
    g = ok(alice.post("/api/games", json={"name": "Duel", "mode": "vs", **kw}))
    ok(bob.post("/api/games/join", json={"invite_code": g["invite_code"]}))
    return ok(alice.post(f"/api/games/{g['id']}/start"))


def act(c, gid, actions):
    return c.post(f"/api/games/{gid}/park/actions", json={"actions": actions})


def test_actions_change_draft(alice):
    g = solo(alice)
    park = ok(act(alice, g["id"], BUILD))
    assert {o["key"] for o in park["objects"]} == {"carousel", "burger_stall"}
    assert park["money"] < 800_000
    # reload sees the same draft (server is the source of truth)
    assert ok(alice.get(f"/api/games/{g['id']}/park"))["objects"] == park["objects"]


def test_overspend_422_and_draft_unchanged(alice):
    g = solo(alice)
    before = ok(alice.get(f"/api/games/{g['id']}/park"))
    many = [{"type": "place", "key": "sky_wheel", "x": 2 + (i % 6) * 6, "y": 2 + (i // 6) * 6}
            for i in range(10)]
    r = act(alice, g["id"], many)
    assert r.status_code == 422
    d = r.json()["detail"]
    assert d["code"] == "invalid_action" and isinstance(d["index"], int) and d["index"] > 0
    assert ok(alice.get(f"/api/games/{g['id']}/park")) == before


def test_locked_item_rejected(alice):
    g = solo(alice)
    r = act(alice, g["id"], [{"type": "place", "key": "timber_twister", "x": 2, "y": 2}])
    assert r.status_code == 422 and "locked" in r.json()["detail"]["message"]


def test_reset_restores_committed(alice):
    g = solo(alice)
    ok(act(alice, g["id"], BUILD))
    park = ok(alice.post(f"/api/games/{g['id']}/park/reset"))
    assert park["objects"] == [] and park["money"] == 800_000


def test_solo_end_turn_runs_month(alice, app):
    g = solo(alice)
    ok(act(alice, g["id"], BUILD))
    g2 = ok(alice.post(f"/api/games/{g['id']}/end-turn"))
    assert g2["month"] == 2 and g2["last_result_month"] == 1 and not g2["processing"]
    assert g2["players"][0]["locked"] is False
    res = ok(alice.get(f"/api/games/{g['id']}/results/1"))
    assert res["month"] == 1 and res["guests"] > 0
    assert set(res["expenses"]) >= {"wages", "upkeep", "interest", "stock"}
    assert [w["day"] for w in res["weather"]] == [1, 2]
    assert res["leaderboard"][0]["park_id"] == g["my_park"]
    assert res["leaderboard"][0]["clan_tag"] is None
    assert res["points_earned"] >= 0 and "goal_progress" in res
    rp = ok(alice.get(f"/api/games/{g['id']}/results/1/replay/1"))
    assert rp["ticks"] == 720 and rp["guests"]
    assert alice.get(f"/api/games/{g['id']}/results/1/replay/9").status_code == 404
    assert alice.get(f"/api/games/{g['id']}/results/2").status_code == 404
    # the built park carried over into month 2
    park = ok(alice.get(f"/api/games/{g['id']}/park"))
    assert len(park["objects"]) == 2 and park["month"] == 2
    hub = app.state.hub
    assert any(m == {"type": "month_ready", "game_id": g["id"], "month": 1} for _, m in hub.sent)


def test_vs_waits_for_everyone_then_locks(alice, bob, app):
    g = vs(alice, bob)
    gid = g["id"]
    ok(act(alice, gid, BUILD))
    g1 = ok(alice.post(f"/api/games/{gid}/end-turn"))
    assert g1["month"] == 1 and next(p for p in g1["players"] if p["username"] == "alice")["locked"]
    r = act(alice, gid, BUILD)
    assert r.status_code == 409 and code_of(r) == "locked"
    assert any(m["type"] == "turn_locked" for _, m in app.state.hub.sent)
    g2 = ok(bob.post(f"/api/games/{gid}/end-turn"))
    assert g2["month"] == 2
    res = ok(bob.get(f"/api/games/{gid}/results/1"))
    assert len(res["leaderboard"]) == 2
    # VS: peek at the rival park (committed state only)
    rival = ok(bob.get(f"/api/games/{gid}/parks/{g['parks'][0]['id']}"))
    assert len(rival["objects"]) in (0, 2)
    other = ok(bob.get(f"/api/games/{gid}/results/1", params={"park_id": g1["my_park"]}))
    assert other["month"] == 1


def test_deadline_discards_unlocked_draft(alice, bob, app):
    g = vs(alice, bob)
    gid = g["id"]
    ok(act(alice, gid, BUILD))  # alice builds but never ends turn
    ok(act(bob, gid, BUILD[:1]))
    ok(bob.post(f"/api/games/{gid}/end-turn"))
    with app.state.sessionmaker() as db:
        game = db.get(Game, gid)
        game.deadline = utcnow() - timedelta(minutes=1)
        db.commit()
        assert check_deadlines(db, app.state.settings, app.state.hub) == 1
    g2 = ok(alice.get(f"/api/games/{gid}"))
    assert g2["month"] == 2
    assert ok(alice.get(f"/api/games/{gid}/park"))["objects"] == []  # discarded
    bobpark = ok(bob.get(f"/api/games/{gid}/park"))
    assert sum(bobpark["paths"]) > 4  # kept


def test_actions_after_close_409(alice, bob, app):
    g = vs(alice, bob)
    gid = g["id"]
    with app.state.sessionmaker() as db:
        game = db.get(Game, gid)
        game.processing = True
        db.commit()
    r = act(alice, gid, BUILD)
    assert r.status_code == 409 and code_of(r) == "turn_closed"
    assert alice.post(f"/api/games/{gid}/end-turn").status_code == 409


def test_test_close_turn_endpoint(alice, bob):
    g = vs(alice, bob)
    g2 = ok(alice.post(f"/api/test/games/{g['id']}/close-turn"))
    assert g2["month"] == 2 and g2["last_result_month"] == 1


def test_game_end_vs_winner_and_points(alice, bob, app):
    g = vs(alice, bob, max_months=1)
    gid = g["id"]
    ok(act(alice, gid, BUILD))
    ok(alice.post(f"/api/games/{gid}/end-turn"))
    end = ok(bob.post(f"/api/games/{gid}/end-turn"))
    assert end["status"] == "finished" and end["deadline"] is None
    assert end["winner_park_id"] in {p["id"] for p in end["parks"]}
    outcomes = {p["id"]: p["outcome"] for p in end["parks"]}
    assert sorted(outcomes.values()) == ["lost", "won"]
    assert end["points_awarded"] is not None
    assert any(m["type"] == "game_over" for _, m in app.state.hub.sent)
    r = act(alice, gid, BUILD)
    assert r.status_code == 409 and code_of(r) == "turn_closed"
    with app.state.sessionmaker() as db:
        subjects = [o.subject for o in db.query(Outbox).all()]
    assert any("game over" in s for s in subjects)


def test_goal_reached_completes_scenario_and_unlocks_next(alice, app):
    g = solo(alice, max_months=1)
    with app.state.sessionmaker() as db:
        game = db.get(Game, g["id"])
        game.goal_target = 1  # any park value reaches it
        db.commit()
    ok(act(alice, g["id"], BUILD))
    end = ok(alice.post(f"/api/games/{g['id']}/end-turn"))
    assert end["status"] == "finished" and end["outcome"] == "won"
    prof = ok(alice.get("/api/me/profile"))
    assert {"scenario": "meadow", "difficulty": "easy", "mode": "solo"} in prof["completed"]
    assert prof["points"] >= 20  # easy completion bonus
    # normal difficulty for meadow is now open; the next map still needs meadow on normal
    assert ok(alice.post("/api/games", json={"name": "Again", "mode": "solo", "difficulty": "normal"}))
    r = alice.post("/api/games", json={"name": "River", "mode": "solo", "scenario": "riverside"})
    assert r.status_code == 403


def test_solo_lost_when_goal_missed(alice):
    g = solo(alice, max_months=1)
    end = ok(alice.post(f"/api/games/{g['id']}/end-turn"))
    assert end["outcome"] == "lost" and end["winner_park_id"] is None


def test_coop_clan_game_earns_clan_points(alice, bob, app):
    red = ok(alice.post("/api/clans", json={"name": "Red Rockets", "tag": "RED"}))
    ok(bob.post("/api/clans/join", json={"invite_code": red["invite_code"]}))
    g = ok(alice.post("/api/games", json={"name": "Red Land", "mode": "coop", "max_months": 1}))
    ok(bob.post("/api/games/join", json={"invite_code": g["invite_code"]}))
    g = ok(alice.post(f"/api/games/{g['id']}/start"))
    assert g["parks"][0]["clan_tag"] == "RED"
    ok(act(alice, g["id"], BUILD))
    ok(alice.post(f"/api/games/{g['id']}/end-turn"))
    end = ok(bob.post(f"/api/games/{g['id']}/end-turn"))
    assert end["status"] == "finished"
    res = ok(alice.get(f"/api/games/{g['id']}/results/1"))
    assert res["leaderboard"][0]["clan_tag"] == "RED"
    with app.state.sessionmaker() as db:
        users = {u.username: u.points for u in db.query(User).all()}
    clan = ok(alice.get(f"/api/clans/{red['id']}"))
    assert users["alice"] == users["bob"] == end["points_awarded"]
    # the clan earns the park's points once (not once per member)
    assert clan["points"] == end["points_awarded"]


def test_websocket_receives_month_ready(alice, app):
    g = solo(alice)
    with alice.websocket_connect("/api/ws") as ws:
        assert ws.receive_json()["type"] == "hello"
        ok(alice.post(f"/api/games/{g['id']}/end-turn"))
        msg = ws.receive_json()
        while msg["type"] != "month_ready":
            msg = ws.receive_json()
        assert msg == {"type": "month_ready", "game_id": g["id"], "month": 1}


def test_websocket_rejects_anonymous(client_factory):
    import pytest
    from starlette.websockets import WebSocketDisconnect

    c = client_factory()
    with pytest.raises(WebSocketDisconnect):
        with c.websocket_connect("/api/ws") as ws:
            ws.receive_json()


def test_outbox_mail_per_month(alice, app):
    g = solo(alice)
    ok(alice.post(f"/api/games/{g['id']}/end-turn"))
    mails = ok(alice.get("/api/test/outbox"))
    assert any("month 1 results" in m["subject"] for m in mails)
