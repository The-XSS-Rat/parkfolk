"""Static analysis of a park layout: walkable tiles, flow fields, theming."""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass

import numpy as np

from ..catalog import CATALOG, ENTRANCE

INF = 1_000_000


@dataclass
class Dest:
    obj_id: str | None  # None = park exit
    key: str | None
    kind: str  # ride | shop | exit
    tile: int  # entrance tile index (or -1 if outside the map)


def neighbors_table(walk: np.ndarray, w: int, h: int) -> np.ndarray:
    n = w * h
    nb = np.full((n, 4), -1, dtype=np.int32)
    for i in range(n):
        if not walk[i]:
            continue
        x, y = i % w, i // w
        for k, (dx, dy) in enumerate(((0, -1), (1, 0), (0, 1), (-1, 0))):
            nx, ny = x + dx, y + dy
            if 0 <= nx < w and 0 <= ny < h and walk[ny * w + nx]:
                nb[i, k] = ny * w + nx
    return nb


def flow_field(target: int, nb: np.ndarray, walk: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    n = nb.shape[0]
    dist = np.full(n, INF, dtype=np.int32)
    nxt = np.arange(n, dtype=np.int32)
    if target < 0 or not walk[target]:
        return dist, nxt
    dist[target] = 0
    q = deque([target])
    nbl = nb.tolist()
    while q:
        c = q.popleft()
        d = dist[c] + 1
        for m in nbl[c]:
            if m >= 0 and dist[m] > d:
                dist[m] = d
                nxt[m] = c
                q.append(m)
    return dist, nxt


@dataclass
class ParkGrid:
    w: int
    h: int
    walk: np.ndarray  # bool[N]
    queue: np.ndarray  # bool[N]
    nb: np.ndarray  # int[N,4]
    dests: list[Dest]
    dist: np.ndarray  # int[D,N]
    nxt: np.ndarray  # int[D,N]
    theme_bonus: np.ndarray  # float[N] 0..1
    rest: np.ndarray  # float[N] bench nearby
    queue_tiles: np.ndarray  # int[D] queue tiles connected to each entrance
    entrance: int
    path_tiles: int


def _entrance_tile(obj: dict, w: int, h: int) -> int:
    item = CATALOG[obj["key"]]
    ex, ey = item.entrance
    x, y = obj["x"] + ex, obj["y"] + ey
    if 0 <= x < w and 0 <= y < h:
        return y * w + x
    return -1


def theme_field(park: dict, w: int, h: int, radius: int = 2) -> tuple[np.ndarray, np.ndarray]:
    themes = ["generic", "jungle", "haunted"]
    appeal = np.zeros((len(themes), h, w), dtype=np.float32)
    bench = np.zeros((h, w), dtype=np.float32)
    for obj in park["objects"]:
        item = CATALOG[obj["key"]]
        if item.kind == "scenery":
            ti = themes.index(item.theme) if item.theme else 0
            appeal[ti, obj["y"], obj["x"]] += item.appeal
            if obj["key"] == "bench":
                bench[obj["y"], obj["x"]] = 1
        elif item.theme:
            ti = themes.index(item.theme)
            share = 2.0 / (item.w * item.h)
            for dy in range(item.h):
                for dx in range(item.w):
                    appeal[ti, obj["y"] + dy, obj["x"] + dx] += share

    def spread(a: np.ndarray, r: int) -> np.ndarray:
        p = np.pad(a, r)
        out = np.zeros_like(a)
        for dy in range(2 * r + 1):
            for dx in range(2 * r + 1):
                out += p[dy:dy + a.shape[0], dx:dx + a.shape[1]]
        return out

    sp = np.stack([spread(appeal[i], radius) for i in range(len(themes))])
    total = sp.sum(axis=0)
    themed = sp[1:].sum(axis=0)
    dominant = sp[1:].max(axis=0)
    coherence = np.where(themed > 0, dominant / np.maximum(total, 1e-6), 0.0)
    score = np.minimum(1.0, total / 6.0)
    bonus = score * (0.5 + 0.5 * coherence)
    rest = np.minimum(1.0, spread(bench, 1))
    return bonus.reshape(-1).astype(np.float32), rest.reshape(-1).astype(np.float32)


def build_grid(park: dict) -> ParkGrid:
    w, h = park["w"], park["h"]
    paths = np.asarray(park["paths"], dtype=np.int8)
    walk = paths > 0
    queue = paths == 2
    nb = neighbors_table(walk, w, h)
    dests: list[Dest] = []
    for obj in park["objects"]:
        item = CATALOG[obj["key"]]
        if item.kind in ("ride", "shop"):
            dests.append(Dest(obj["id"], obj["key"], item.kind, _entrance_tile(obj, w, h)))
    entrance = ENTRANCE[1] * w + ENTRANCE[0]
    dests.append(Dest(None, None, "exit", entrance))
    D, N = len(dests), w * h
    dist = np.empty((D, N), dtype=np.int32)
    nxt = np.empty((D, N), dtype=np.int32)
    for d, dest in enumerate(dests):
        dist[d], nxt[d] = flow_field(dest.tile, nb, walk)
    # queue tiles connected (through queue tiles) to each entrance
    qt = np.zeros(D, dtype=np.int32)
    nbl = nb.tolist()
    for d, dest in enumerate(dests):
        if dest.kind != "ride" or dest.tile < 0 or not walk[dest.tile]:
            continue
        t = dest.tile
        start = [m for m in nbl[t] if m >= 0 and queue[m]] + ([t] if queue[t] else [])
        seen = set(start)
        stack = list(start)
        while stack:
            c = stack.pop()
            for m in nbl[c]:
                if m >= 0 and queue[m] and m not in seen:
                    seen.add(m)
                    stack.append(m)
        qt[d] = min(len(seen), 40)
    bonus, rest = theme_field(park, w, h)
    return ParkGrid(w, h, walk, queue, nb, dests, dist, nxt, bonus, rest, qt, entrance, int(walk.sum()))
