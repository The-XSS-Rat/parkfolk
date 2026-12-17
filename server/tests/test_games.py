"""Hosting, joining and starting games in all four modes."""
from helpers import code_of, ok


def make_game(c, **kw):
    body = {"name": "Sunny Acres", "mode": "vs", **kw}
    return c.post("/api/games", json=body)


def test_create_vs_game_lobby(alice):
    g = ok(make_game(alice))
    assert g["status"] == "lobby" and g["mode"] == "vs" and g["difficulty"] == "easy"
    assert len(g["invite_code"]) == 8
    assert g["players"][0]["username"] == "alice" and g["players"][0]["is_host"]
    assert g["parks"][0]["name"] == "alice's Park"
    assert g["goal"] == {"metric": "park_value", "target": g["goal"]["target"]} and g["goal"]["target"] > 0
    assert ok(alice.get("/api/games"))[0]["players"] == 1


def test_solo_starts_immediately_and_cannot_be_joined(alice, bob):
    g = ok(make_game(alice, mode="solo"))
    assert g["status"] == "running" and g["month"] == 1 and g["deadline"]
    r = bob.post("/api/games/join", json={"invite_code": g["invite_code"]})
    assert r.status_code == 409 and code_of(r) == "solo_game"


def test_vs_join_gives_each_player_a_park(alice, bob, client_factory):
    g = ok(make_game(alice))
    g2 = ok(bob.post("/api/games/join", json={"invite_code": g["invite_code"].lower()}))
    assert len(g2["parks"]) == 2 and g2["my_park"] != g["my_park"]
    # joining twice is harmless
    assert len(ok(bob.post("/api/games/join", json={"invite_code": g["invite_code"]}))["players"]) == 2
    # not the host -> cannot start
    r = bob.post(f"/api/games/{g['id']}/start")
    assert r.status_code == 403
    started = ok(alice.post(f"/api/games/{g['id']}/start"))
    assert started["status"] == "running" and started["month"] == 1
    late = client_factory("carol")
    r = late.post("/api/games/join", json={"invite_code": g["invite_code"]})
    assert r.status_code == 409 and code_of(r) == "game_started"


def test_vs_needs_two_parks(alice):
    g = ok(make_game(alice))
    r = alice.post(f"/api/games/{g['id']}/start")
    assert r.status_code == 409 and code_of(r) == "not_enough_teams"


def test_coop_shares_one_park(alice, bob):
    g = ok(make_game(alice, mode="coop", name="Together Land"))
    g2 = ok(bob.post("/api/games/join", json={"invite_code": g["invite_code"]}))
    assert len(g2["parks"]) == 1 and g2["my_park"] == g["my_park"]
    assert g2["parks"][0]["name"] == "Together Land"
    assert len(g2["parks"][0]["player_ids"]) == 2
    assert ok(alice.post(f"/api/games/{g['id']}/start"))["status"] == "running"


def test_vs_max_eight(alice, client_factory):
    g = ok(make_game(alice))
    for i in range(7):
        ok(client_factory(f"player{i}").post("/api/games/join", json={"invite_code": g["invite_code"]}))
    r = client_factory("player9").post("/api/games/join", json={"invite_code": g["invite_code"]})
    assert r.status_code == 409 and code_of(r) == "game_full"


def _clan(c, name, tag):
    return ok(c.post("/api/clans", json={"name": name, "tag": tag}))


def test_clan_vs_teams_by_clan(alice, bob, client_factory):
    carol, dave = client_factory("carol"), client_factory("dave")
    red = _clan(alice, "Red Rockets", "red")
    ok(bob.post("/api/clans/join", json={"invite_code": red["invite_code"]}))
    _clan(carol, "Blue Bats", "BLU")
    g = ok(make_game(alice, mode="clan_vs"))
    assert g["parks"][0]["name"] == "[RED] Red Rockets" and g["parks"][0]["clan_tag"] == "RED"
    ok(bob.post("/api/games/join", json={"invite_code": g["invite_code"]}))
    g = ok(carol.post("/api/games/join", json={"invite_code": g["invite_code"]}))
    assert len(g["parks"]) == 2
    red_park = next(p for p in g["parks"] if p["clan_tag"] == "RED")
    assert len(red_park["player_ids"]) == 2
    r = dave.post("/api/games/join", json={"invite_code": g["invite_code"]})
    assert r.status_code == 403 and code_of(r) == "clan_required"
    assert ok(alice.post(f"/api/games/{g['id']}/start"))["status"] == "running"


def test_clan_vs_host_needs_clan(alice):
    r = make_game(alice, mode="clan_vs")
    assert r.status_code == 403 and code_of(r) == "clan_required"


def test_locked_difficulty_and_unknown_scenario(alice):
    r = make_game(alice, difficulty="hard")
    assert r.status_code == 403 and code_of(r) == "locked"
    r = make_game(alice, scenario="moon_base")
    assert r.status_code == 404
    r = make_game(alice, scenario="riverside")  # needs meadow completed
    assert r.status_code == 403 and code_of(r) == "locked"
    r = make_game(alice, scenario="festival_grounds", mode="coop")  # clan-only
    assert r.status_code == 403


def test_bad_inputs(alice):
    assert code_of(make_game(alice, name="")) == "bad_name"
    assert code_of(make_game(alice, mode="battle")) == "bad_mode"
    assert code_of(make_game(alice, max_months=0)) == "bad_months"


def test_outsider_cannot_see_game(alice, bob):
    g = ok(make_game(alice))
    assert bob.get(f"/api/games/{g['id']}").status_code == 403
    assert bob.get(f"/api/games/{g['id']}/park").status_code == 403
    assert alice.get("/api/games/9999").status_code == 404
    assert bob.post("/api/games/join", json={"invite_code": "ZZZZZZZZ"}).status_code == 404


def test_catalog_and_draft_show_locked_items(alice):
    cat = ok(alice.get("/api/catalog"))
    assert cat
    g = ok(make_game(alice, mode="solo"))
    park = ok(alice.get(f"/api/games/{g['id']}/park"))
    assert "carousel" in park["available"] and "timber_twister" not in park["available"]
    assert park["money"] == 800_000 and "next_id" not in park
