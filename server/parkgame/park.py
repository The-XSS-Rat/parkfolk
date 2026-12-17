"""Park state and the rules for changing it. Pure functions on plain dicts."""
from __future__ import annotations

import copy

from .catalog import (
    CATALOG,
    DEFAULT_ENTRY_PRICE,
    FIXED_PATHS,
    MAP_H,
    MAP_W,
    MAX_LOAN,
    MAX_STAFF,
    PATH_COST,
    QUEUE_COST,
    REFUND_RATE,
    STAFF_WAGES,
    START_MONEY,
)

PATH_NONE, PATH, QUEUE = 0, 1, 2
MAX_PRICE = 100


class ActionError(Exception):
    def __init__(self, index: int, message: str):
        super().__init__(message)
        self.index = index
        self.message = message


def new_park(
    park_id: int,
    name: str,
    *,
    terrain: list[int] | None = None,
    available: list[str] | None = None,
    start_money: int = START_MONEY,
) -> dict:
    paths = [PATH_NONE] * (MAP_W * MAP_H)
    for x, y in FIXED_PATHS:
        paths[y * MAP_W + x] = PATH
    return {
        "park_id": park_id,
        "name": name,
        "month": 1,
        "w": MAP_W,
        "h": MAP_H,
        "paths": paths,
        "objects": [],
        "next_id": 1,
        "entry_price": DEFAULT_ENTRY_PRICE,
        "staff": {role: 0 for role in STAFF_WAGES},
        "money": start_money,
        "terrain": list(terrain) if terrain else [0] * (MAP_W * MAP_H),
        "available": list(available) if available is not None else list(CATALOG),
        "loan": 0,
        "rating": 500,
        "reputation": 500,
        "locked": False,
    }


def public_state(state: dict, locked: bool = False) -> dict:
    out = {k: v for k, v in state.items() if k != "next_id"}
    out["locked"] = locked
    return out


def footprint(key: str, x: int, y: int) -> list[tuple[int, int]]:
    item = CATALOG[key]
    return [(x + dx, y + dy) for dy in range(item.h) for dx in range(item.w)]


def occupied_tiles(state: dict) -> dict[tuple[int, int], str]:
    occ: dict[tuple[int, int], str] = {}
    for obj in state["objects"]:
        for t in footprint(obj["key"], obj["x"], obj["y"]):
            occ[t] = obj["id"]
    return occ


def object_value(state: dict) -> int:
    return sum(int(CATALOG[o["key"]].cost * REFUND_RATE) for o in state["objects"])


def park_value(state: dict) -> int:
    """Money minus debt plus resale value of everything built."""
    paths = sum(1 for p in state["paths"] if p)
    return int(state["money"] - state["loan"] + object_value(state) + paths * PATH_COST * REFUND_RATE)


def _in_bounds(x: int, y: int) -> bool:
    return 0 <= x < MAP_W and 0 <= y < MAP_H


def _water(state: dict, x: int, y: int) -> bool:
    terrain = state.get("terrain")
    return bool(terrain and terrain[y * MAP_W + x])


def _tiles(raw, index: int) -> list[tuple[int, int]]:
    if not isinstance(raw, list) or len(raw) > MAP_W * MAP_H:
        raise ActionError(index, "tiles must be a list")
    out = []
    for t in raw:
        if not (isinstance(t, (list, tuple)) and len(t) == 2 and all(isinstance(v, int) for v in t)):
            raise ActionError(index, "each tile must be [x, y]")
        if not _in_bounds(t[0], t[1]):
            raise ActionError(index, f"tile {t} is outside the park")
        out.append((t[0], t[1]))
    return out


def _spend(state: dict, amount: int, index: int) -> None:
    if amount > state["money"]:
        raise ActionError(index, f"not enough money (need {amount}, have {state['money']})")
    state["money"] -= amount


def _apply(state: dict, action: dict, index: int) -> None:
    if not isinstance(action, dict):
        raise ActionError(index, "action must be an object")
    kind = action.get("type")
    occ = occupied_tiles(state)

    if kind == "build_path":
        path_kind = action.get("kind", "path")
        if path_kind not in ("path", "queue"):
            raise ActionError(index, "kind must be path or queue")
        value = PATH if path_kind == "path" else QUEUE
        unit = PATH_COST if value == PATH else QUEUE_COST
        tiles = [t for t in dict.fromkeys(_tiles(action.get("tiles"), index))]
        todo = []
        for t in tiles:
            if t in occ:
                raise ActionError(index, f"tile {list(t)} is occupied")
            if t in FIXED_PATHS:
                continue
            if _water(state, *t):
                raise ActionError(index, f"tile {list(t)} is water")
            if state["paths"][t[1] * MAP_W + t[0]] != value:
                todo.append(t)
        _spend(state, unit * len(todo), index)
        for x, y in todo:
            state["paths"][y * MAP_W + x] = value

    elif kind == "remove_path":
        for x, y in _tiles(action.get("tiles"), index):
            if (x, y) in FIXED_PATHS:
                raise ActionError(index, "the entrance path can't be removed")
            state["paths"][y * MAP_W + x] = PATH_NONE

    elif kind == "place":
        key = action.get("key")
        x, y = action.get("x"), action.get("y")
        if key not in CATALOG:
            raise ActionError(index, f"unknown item {key!r}")
        if not isinstance(x, int) or not isinstance(y, int):
            raise ActionError(index, "x and y must be integers")
        item = CATALOG[key]
        if key not in state.get("available", CATALOG):
            raise ActionError(index, f"{item.name} is locked")
        for tx, ty in footprint(key, x, y):
            if not _in_bounds(tx, ty):
                raise ActionError(index, f"{item.name} doesn't fit there")
            if _water(state, tx, ty):
                raise ActionError(index, "can't build on water")
            if (tx, ty) in occ:
                raise ActionError(index, "something is already there")
            if state["paths"][ty * MAP_W + tx]:
                raise ActionError(index, "can't build on a path")
        _spend(state, item.cost, index)
        oid = f"o{state['next_id']}"
        state["next_id"] += 1
        state["objects"].append({"id": oid, "key": key, "x": x, "y": y, "price": item.default_price})

    elif kind == "remove":
        oid = action.get("id")
        for i, obj in enumerate(state["objects"]):
            if obj["id"] == oid:
                item = CATALOG[obj["key"]]
                state["money"] += int(item.cost * (REFUND_RATE if item.kind != "shop" else 1))
                del state["objects"][i]
                break
        else:
            raise ActionError(index, f"no object {oid!r}")

    elif kind == "set_price":
        price = action.get("price")
        if not isinstance(price, int) or not 0 <= price < MAX_PRICE:
            raise ActionError(index, f"price must be a whole number 0–{MAX_PRICE}")
        target = action.get("target")
        if target == "park":
            state["entry_price"] = price
        else:
            for obj in state["objects"]:
                if obj["id"] == target:
                    if CATALOG[obj["key"]].kind == "scenery":
                        raise ActionError(index, "scenery has no price")
                    obj["price"] = price
                    break
            else:
                raise ActionError(index, f"no object {target!r}")

    elif kind == "set_staff":
        role, count = action.get("role"), action.get("count")
        if role not in STAFF_WAGES:
            raise ActionError(index, f"unknown staff role {role!r}")
        if not isinstance(count, int) or not 0 <= count <= MAX_STAFF:
            raise ActionError(index, f"count must be 0–{MAX_STAFF}")
        state["staff"][role] = count

    elif kind == "loan":
        amount = action.get("amount")
        if not isinstance(amount, int) or amount == 0:
            raise ActionError(index, "amount must be a non-zero whole number")
        if amount > 0:
            if state["loan"] + amount > MAX_LOAN:
                raise ActionError(index, f"loan limit is {MAX_LOAN}")
            state["loan"] += amount
            state["money"] += amount
        else:
            repay = -amount
            if repay > state["loan"]:
                raise ActionError(index, "can't repay more than you owe")
            _spend(state, repay, index)
            state["loan"] -= repay
    else:
        raise ActionError(index, f"unknown action type {kind!r}")


def apply_actions(state: dict, actions: list[dict]) -> dict:
    """Apply actions in order to a copy of state. All-or-nothing."""
    if not isinstance(actions, list):
        raise ActionError(0, "actions must be a list")
    new = copy.deepcopy(state)
    for i, action in enumerate(actions):
        _apply(new, action, i)
    return new
