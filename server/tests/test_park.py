from parkgame.catalog import CATALOG, PATH_COST
import pytest

from parkgame.catalog import MAP_W, MAX_LOAN, PATH_COST, START_MONEY
from parkgame.park import ActionError, apply_actions, new_park, park_value


def idx(x, y):
    return y * MAP_W + x


def test_entrance_paths_preset():
    s = new_park(1, "P")
    assert all(s["paths"][idx(20, y)] == 1 for y in range(36, 40))
    assert s["money"] == START_MONEY


def test_build_path_charges_per_new_tile():
    s = apply_actions(new_park(1, "P"), [{"type": "build_path", "tiles": [[20, 35], [20, 34], [20, 36]], "kind": "path"}])
    assert s["money"] == START_MONEY - 2 * PATH_COST  # (20,36) already a path
    assert s["paths"][idx(20, 35)] == 1


def test_place_and_overlap_and_bounds():
    s = apply_actions(new_park(1, "P"), [{"type": "place", "key": "carousel", "x": 10, "y": 10}])
    assert s["money"] == START_MONEY - CATALOG["carousel"].cost
    assert s["objects"][0]["id"] == "o1" and s["objects"][0]["price"] == 2
    with pytest.raises(ActionError):
        apply_actions(s, [{"type": "place", "key": "fern", "x": 11, "y": 11}])
    with pytest.raises(ActionError):
        apply_actions(s, [{"type": "place", "key": "carousel", "x": 38, "y": 0}])
    with pytest.raises(ActionError):
        apply_actions(s, [{"type": "place", "key": "fern", "x": 20, "y": 37}])  # on path


def test_remove_refunds_half():
    s = apply_actions(new_park(1, "P"), [{"type": "place", "key": "carousel", "x": 10, "y": 10}])
    s = apply_actions(s, [{"type": "remove", "id": "o1"}])
    assert s["money"] == START_MONEY - CATALOG["carousel"].cost // 2 and s["objects"] == []


def test_fixed_entrance_path_cannot_be_removed():
    with pytest.raises(ActionError):
        apply_actions(new_park(1, "P"), [{"type": "remove_path", "tiles": [[20, 38]]}])


def test_insufficient_money_reports_index_and_leaves_state():
    s = new_park(1, "P")
    s["money"] = CATALOG["timber_twister"].cost * 3 // 2  # enough for one, not two
    start = s["money"]
    actions = [{"type": "place", "key": "timber_twister", "x": 0, "y": 0},
               {"type": "place", "key": "timber_twister", "x": 10, "y": 0}]
    with pytest.raises(ActionError) as e:
        apply_actions(s, actions)
    assert e.value.index == 1
    assert s["money"] == start and s["objects"] == []


def test_loan_limits_and_repay():
    half = MAX_LOAN // 2
    s = apply_actions(new_park(1, "P"), [{"type": "loan", "amount": half}])
    assert s["loan"] == half and s["money"] == START_MONEY + half
    with pytest.raises(ActionError):
        apply_actions(s, [{"type": "loan", "amount": MAX_LOAN - half + 1}])
    s = apply_actions(s, [{"type": "loan", "amount": -50000}])
    assert s["loan"] == half - 50000


def test_staff_and_prices():
    s = apply_actions(new_park(1, "P"), [
        {"type": "set_staff", "role": "handyman", "count": 3},
        {"type": "place", "key": "burger_stall", "x": 5, "y": 5},
        {"type": "set_price", "target": "o1", "price": 4},
        {"type": "set_price", "target": "park", "price": 15},
    ])
    assert s["staff"]["handyman"] == 3 and s["objects"][0]["price"] == 4 and s["entry_price"] == 15
    with pytest.raises(ActionError):
        apply_actions(s, [{"type": "set_price", "target": "park", "price": -1}])


def test_unknown_action_and_bad_tiles():
    with pytest.raises(ActionError):
        apply_actions(new_park(1, "P"), [{"type": "fly"}])
    with pytest.raises(ActionError):
        apply_actions(new_park(1, "P"), [{"type": "build_path", "tiles": [[99, 0]]}])


def test_park_value():
    s = new_park(1, "P")
    v0 = park_value(s)
    s2 = apply_actions(s, [{"type": "place", "key": "carousel", "x": 10, "y": 10}])
    assert park_value(s2) == v0 - CATALOG["carousel"].cost // 2


def test_water_and_locked_items():
    terrain = [0] * (40 * 40)
    terrain[idx(5, 5)] = 1
    s = new_park(1, "P", terrain=terrain, available=["carousel", "fern"])
    with pytest.raises(ActionError, match="water"):
        apply_actions(s, [{"type": "build_path", "tiles": [[5, 5]]}])
    with pytest.raises(ActionError, match="water"):
        apply_actions(s, [{"type": "place", "key": "carousel", "x": 4, "y": 4}])
    with pytest.raises(ActionError, match="locked"):
        apply_actions(s, [{"type": "place", "key": "drop_tower", "x": 10, "y": 10}])
    apply_actions(s, [{"type": "place", "key": "fern", "x": 10, "y": 10}])
