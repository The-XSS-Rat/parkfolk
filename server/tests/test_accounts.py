"""Profile, point unlocks, scenarios and clans."""
from helpers import code_of, ok


def test_profile_starts_empty(alice):
    p = ok(alice.get("/api/me/profile"))
    assert p["username"] == "alice" and p["points"] == 0 and p["clan"] is None
    assert p["unlocks"] == [] and p["completed"] == []
    assert {u["key"] for u in p["unlock_shop"]} >= {"timber_twister", "jungle_set"}
    assert not any(u["owned"] for u in p["unlock_shop"])


def test_unlock_with_points(alice):
    r = alice.post("/api/me/unlock", json={"key": "drop_tower"})
    assert r.status_code == 422 and code_of(r) == "not_enough_points"
    ok(alice.post("/api/test/me/points", json={"points": 100}))
    p = ok(alice.post("/api/me/unlock", json={"key": "drop_tower"}))
    assert p["points"] == 60 and "drop_tower" in p["unlocks"]
    r = alice.post("/api/me/unlock", json={"key": "drop_tower"})
    assert r.status_code == 409 and code_of(r) == "already_owned"
    assert alice.post("/api/me/unlock", json={"key": "rocket"}).status_code == 404
    # new games include the unlocked ride
    g = ok(alice.post("/api/games", json={"name": "Tall", "mode": "solo"}))
    assert "drop_tower" in ok(alice.get(f"/api/games/{g['id']}/park"))["available"]


def test_shared_park_pools_unlocks(alice, bob):
    ok(bob.post("/api/test/me/points", json={"points": 200}))
    ok(bob.post("/api/me/unlock", json={"key": "timber_twister"}))
    g = ok(alice.post("/api/games", json={"name": "Pool", "mode": "coop"}))
    ok(bob.post("/api/games/join", json={"invite_code": g["invite_code"]}))
    ok(alice.post(f"/api/games/{g['id']}/start"))
    assert "timber_twister" in ok(alice.get(f"/api/games/{g['id']}/park"))["available"]


def test_scenarios_list(alice):
    scns = ok(alice.get("/api/scenarios"))
    by = {s["key"]: s for s in scns}
    assert set(by) >= {"meadow", "riverside", "misty_hollow", "festival_grounds"}
    meadow = {d["key"]: d for d in by["meadow"]["difficulties"]}
    assert meadow["easy"]["unlocked"] and not meadow["normal"]["unlocked"]
    assert not any(d["unlocked"] for d in by["riverside"]["difficulties"])
    assert by["festival_grounds"]["clan_only"]


def test_clan_lifecycle(alice, bob, client_factory):
    clan = ok(alice.post("/api/clans", json={"name": "Red Rockets", "tag": "red"}))
    assert clan["tag"] == "RED" and clan["invite_code"]
    r = client_factory("eve").post("/api/clans", json={"name": "Other", "tag": "RED"})
    assert r.status_code == 409 and code_of(r) == "clan_exists"
    assert code_of(alice.post("/api/clans", json={"name": "Again", "tag": "AGN"})) == "already_in_clan"
    assert code_of(bob.post("/api/clans", json={"name": "x", "tag": "XX"})) == "bad_name"
    assert code_of(bob.post("/api/clans", json={"name": "Okay Name", "tag": "!"})) == "bad_tag"
    joined = ok(bob.post("/api/clans/join", json={"invite_code": clan["invite_code"]}))
    assert len(joined["members"]) == 2
    # outsiders see the clan but not its invite code
    seen = ok(client_factory("frank").get(f"/api/clans/{clan['id']}"))
    assert seen.get("invite_code") is None
    # only the leader spends clan points
    r = bob.post(f"/api/clans/{clan['id']}/unlock", json={"key": "jungle_set"})
    assert r.status_code == 403
    r = alice.post(f"/api/clans/{clan['id']}/unlock", json={"key": "jungle_set"})
    assert r.status_code == 422 and code_of(r) == "not_enough_points"
    # leader leaves -> bob leads
    ok(alice.post("/api/clans/leave"))
    after = ok(bob.get(f"/api/clans/{clan['id']}"))
    assert after["leader_user_id"] == ok(bob.get("/api/auth/me"))["id"]
    ok(bob.post("/api/clans/leave"))
    assert bob.get(f"/api/clans/{clan['id']}").status_code == 404  # empty clan removed
    assert code_of(bob.post("/api/clans/leave")) == "not_in_clan"


def test_clan_max_four(alice, client_factory):
    clan = ok(alice.post("/api/clans", json={"name": "Full House", "tag": "FH"}))
    for n in ("bea", "cal", "dan"):
        ok(client_factory(n).post("/api/clans/join", json={"invite_code": clan["invite_code"]}))
    r = client_factory("eli").post("/api/clans/join", json={"invite_code": clan["invite_code"]})
    assert r.status_code == 409 and code_of(r) == "clan_full"


def test_test_points_needs_test_mode(client_factory):
    from fastapi.testclient import TestClient

    from parkgame.api.app import create_app
    from conftest import make_settings

    prod = TestClient(create_app(make_settings(test_mode=False)))
    prod.post("/api/auth/register", json={"username": "mallory", "email": "m@x.test", "password": "12345678"})
    assert prod.post("/api/test/me/points", json={"points": 9999}).status_code in (404, 405)
    prod.close()
