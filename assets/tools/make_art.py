"""Parkfolk placeholder art generator.

Draws every sprite procedurally (Pillow + numpy, 3x supersampled) and packs
them into a PixiJS v8 spritesheet:

    client/public/assets/park.png + park.json   (park-N.* if it must split)
    client/public/assets/manifest.json          {"sheets": [...json files]}

Run:  assets/.venv/bin/python assets/tools/make_art.py
"""
from __future__ import annotations

import json
import math
import os
import random
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import props  # noqa: E402
import rides  # noqa: E402
from gfx import PI, S, TAU, Sprite, crop_top, darken, lighten, mix, rgb, shade  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(HERE))
OUT = os.path.join(ROOT, "client", "public", "assets")
TW, TH = 64, 32
MAX_W, MAX_H = 2048, 4096

# =============================================================== tile helpers


def diamond_mask(extra_top=0):
    """Hard (non-AA) diamond for seamless tiling; rows overlap neighbours by 2px
    so no seams appear between tiles."""
    m = np.zeros((TH + extra_top, TW), np.uint8)
    for yy in range(TH):
        hw = 2 * (yy + 1) if yy < TH // 2 else 2 * (TH - yy)
        m[yy + extra_top, max(0, 32 - hw):min(TW, 32 + hw)] = 255
    return m


def uv_grid(wpx, hpx, top_x, top_y, s=S):
    """uv (tile coords) of every pixel centre of a wpx x hpx (final px) canvas
    sampled at s x, with the tile's top corner at (top_x, top_y)."""
    xs = (np.arange(wpx * s) + 0.5) / s - top_x
    ys = (np.arange(hpx * s) + 0.5) / s - top_y
    X, Y = np.meshgrid(xs, ys)
    u = (X / 32 + Y / 16) / 2
    v = (Y / 16 - X / 32) / 2
    return u, v


def torus_noise(u, v, n, seed):
    """Value noise that is periodic over a tile (u,v in [0,1) wrap)."""
    rng = np.random.default_rng(seed)
    g = rng.random((n, n)).astype(np.float32)
    fu, fv = u * n, v * n
    i0 = np.floor(fu).astype(int)
    j0 = np.floor(fv).astype(int)
    tu = fu - i0
    tv = fv - j0
    tu = tu * tu * (3 - 2 * tu)
    tv = tv * tv * (3 - 2 * tv)
    i0m, i1m = i0 % n, (i0 + 1) % n
    j0m, j1m = j0 % n, (j0 + 1) % n
    a = g[j0m, i0m] * (1 - tu) + g[j0m, i1m] * tu
    b = g[j1m, i0m] * (1 - tu) + g[j1m, i1m] * tu
    return a * (1 - tv) + b * tv - 0.5


def to_img(rgb_arr, alpha):
    a = np.dstack([np.clip(rgb_arr, 0, 255), alpha]).astype(np.uint8)
    return Image.fromarray(a, "RGBA")


def down(im, size):
    return im.resize(size, Image.LANCZOS)


# =============================================================== terrain
GRASS = np.array([106, 170, 70], np.float32)


def grass_tile(variant):
    W3, H3 = TW * S, TH * S
    u, v = uv_grid(TW, TH, 32, 0)
    n = torus_noise(u, v, 4, 1) * 10 + torus_noise(u, v, 9, 2) * 7 + torus_noise(u, v, 22, 3) * 5
    col = GRASS[None, None, :] + n[..., None] * np.array([0.7, 1.0, 0.55])
    if variant == 2:
        pn = torus_noise(u, v, 5, 77)
        sun = np.clip((pn - 0.05) * 5, 0, 1)[..., None]
        col = col + sun * np.array([14, 14, 8]) - 3
    img = to_img(col, np.full((H3, W3), 255, np.uint8))
    d = ImageDraw.Draw(img, "RGBA")
    rng = random.Random(10 + variant)

    def P(uu, vv):
        return ((32 + (uu - vv) * 32) * S, ((uu + vv) * 16) * S)

    # grass tufts (inside, away from the edges)
    for _ in range(22):
        uu, vv = rng.uniform(0.12, 0.88), rng.uniform(0.12, 0.88)
        x, y = P(uu, vv)
        dark = rng.random() < 0.55
        c = (80, 138, 52, 200) if dark else (140, 200, 96, 200)
        for k in (-1, 0, 1):
            d.line([(x + k * 1.2 * S, y), (x + k * 2.2 * S + rng.uniform(-0.5, 0.5) * S, y - 2.6 * S)], fill=c,
                   width=S // 2 + 1)
    if variant == 1:  # clover patches
        for _ in range(3):
            cu, cv = rng.uniform(0.25, 0.75), rng.uniform(0.25, 0.75)
            for _ in range(9):
                x, y = P(cu + rng.uniform(-0.09, 0.09), cv + rng.uniform(-0.09, 0.09))
                for a in range(3):
                    ang = a * TAU / 3 + rng.uniform(0, 1)
                    lx, ly = x + math.cos(ang) * 1.0 * S, y + math.sin(ang) * 0.6 * S
                    d.ellipse([lx - 0.9 * S, ly - 0.6 * S, lx + 0.9 * S, ly + 0.6 * S], fill=(78, 140, 58, 230))
    if variant == 3:  # tiny flowers
        for _ in range(7):
            x, y = P(rng.uniform(0.15, 0.85), rng.uniform(0.15, 0.85))
            c = rng.choice([(255, 255, 255), (255, 224, 90), (255, 160, 190), (200, 170, 255)])
            d.ellipse([x - 0.9 * S, y - 0.7 * S, x + 0.9 * S, y + 0.7 * S], fill=c + (255,))
            d.ellipse([x - 0.3 * S, y - 0.3 * S, x + 0.3 * S, y + 0.3 * S], fill=(255, 210, 80, 255))
    out = down(img, (TW, TH))
    a = np.asarray(out).copy()
    a[..., 3] = diamond_mask()
    return Image.fromarray(a, "RGBA")


def water_tile():
    W3, H3 = TW * S, TH * S
    u, v = uv_grid(TW, TH, 32, 0)
    n = torus_noise(u, v, 4, 5) * 10 + torus_noise(u, v, 10, 6) * 6
    base = np.array([66, 146, 206], np.float32)
    col = base[None, None, :] + n[..., None] * np.array([0.6, 0.8, 1.0])
    # ripple highlights: periodic stripes along u+v warped by noise
    w = np.sin((u * 2 + v * 3 + torus_noise(u, v, 3, 9) * 0.8) * TAU * 2)
    hl = np.clip((w - 0.86) * 7, 0, 1)
    col = col + hl[..., None] * np.array([90, 80, 50])
    img = to_img(col, np.full((H3, W3), 255, np.uint8))
    out = down(img, (TW, TH))
    a = np.asarray(out).copy()
    a[..., 3] = diamond_mask()
    return Image.fromarray(a, "RGBA")


# =============================================================== paths
PATH_STONE = np.array([218, 194, 152], np.float32)
PATH_MORTAR = np.array([178, 150, 112], np.float32)
PATH_CURB = np.array([238, 226, 200], np.float32)
PATH_EDGE = np.array([132, 112, 86], np.float32)
QUEUE_STONE = np.array([190, 100, 82], np.float32)
QUEUE_MORTAR = np.array([142, 70, 58], np.float32)
QUEUE_CURB = np.array([236, 214, 186], np.float32)
ROPE = (44, 56, 110)
BRASS = (230, 186, 84)
HW = 0.33          # path half width (tile units)
N_, E_, S_, W_ = 1, 2, 4, 8


def path_shape(u, v, mask):
    cu, cv = np.abs(u - 0.5), np.abs(v - 0.5)
    inside = (cu <= HW) & (cv <= HW)
    if mask & N_:
        inside |= (cu <= HW) & (v <= 0.5)
    if mask & S_:
        inside |= (cu <= HW) & (v >= 0.5)
    if mask & E_:
        inside |= (cv <= HW) & (u >= 0.5)
    if mask & W_:
        inside |= (cv <= HW) & (u <= 0.5)
    return inside


def path_tile(mask, queue=False):
    extra = 10 if queue else 0
    # margin canvas: 128 x (64+extra) final px, tile top corner at (64, 16+extra)
    MW, MH = 128, 64 + extra
    tx, ty = 64, 16 + extra
    u, v = uv_grid(MW, MH, tx, ty)
    shape = path_shape(u, v, mask).astype(np.uint8) * 255
    sh = Image.fromarray(shape, "L").filter(ImageFilter.GaussianBlur(2.2 * S))
    shape = Image.fromarray((np.asarray(sh) > 127).astype(np.uint8) * 255, "L")
    e1 = shape.filter(ImageFilter.MinFilter(2 * S + 1))      # ~1px dark edge
    e2 = e1.filter(ImageFilter.MinFilter(2 * S + 1))         # +1..2px curb
    e2 = e2.filter(ImageFilter.MinFilter(3))
    A = np.asarray(shape) > 0
    B1 = np.asarray(e1) > 0
    B2 = np.asarray(e2) > 0
    stone, mortar, curb = (QUEUE_STONE, QUEUE_MORTAR, QUEUE_CURB) if queue else (PATH_STONE, PATH_MORTAR, PATH_CURB)
    # paver pattern (periodic per tile -> seamless)
    rows = 6
    rr = v * rows
    ri = np.floor(rr).astype(int)
    off = np.where(ri % 2 == 0, 0.0, 0.125)
    cc = (u + off) * 4
    ci = np.floor(cc).astype(int)
    fr, fc = rr - ri, cc - ci
    mort = (fr < 0.09) | (fc < 0.06)
    rng = np.random.default_rng(42 if not queue else 43)
    var = rng.uniform(-9, 9, size=(rows + 2, 8))
    jitter = var[(ri % rows) + 1, ci % 4 + 1] if True else 0
    col = stone[None, None, :] + jitter[..., None]
    n = torus_noise(u % 1.0, v % 1.0, 12, 8) * 8
    col = col + n[..., None]
    # top-left bevel highlight on each paver
    bev = (fr < 0.2) & ~mort
    col = np.where(bev[..., None], col + 10, col)
    col = np.where(mort[..., None], mortar[None, None, :], col)
    col = np.where((A & ~B2)[..., None], curb[None, None, :], col)
    col = np.where((A & ~B1)[..., None], PATH_EDGE[None, None, :], col)
    alpha = np.where(A, 255, 0).astype(np.uint8)
    big = to_img(col, alpha)
    # crop the tile region (+extra on top) and downsample
    crop = big.crop((32 * S, 16 * S, 96 * S, (48 + extra) * S))
    out = down(crop, (TW, TH + extra))
    a = np.asarray(out).copy()
    dm = diamond_mask(extra)
    a[..., 3] = (a[..., 3].astype(np.uint16) * dm // 255).astype(np.uint8)
    tile = Image.fromarray(a, "RGBA")
    if queue:
        tile.alpha_composite(queue_ropes(mask, extra))
    return tile


def queue_ropes(mask, extra):
    W3, H3 = TW * S, (TH + extra) * S
    img = Image.new("RGBA", (W3, H3), (0, 0, 0, 0))
    d = ImageDraw.Draw(img, "RGBA")

    def P(uu, vv, z=0.0):
        return ((32 + (uu - vv) * 32) * S, (extra + (uu + vv) * 16 - z) * S)

    lo, hi = 0.5 - HW + 0.05, 0.5 + HW - 0.05
    ZR = 6.5
    segs = []   # (p, q, sag_phase0, sag_phase1, span) in uv

    def rope(a, b, t0=0.0, t1=1.0):
        pts = []
        for k in range(9):
            s = k / 8
            uu = a[0] + (b[0] - a[0]) * s
            vv = a[1] + (b[1] - a[1]) * s
            t = t0 + (t1 - t0) * s
            pts.append(P(uu, vv, ZR - 1.6 * math.sin(PI * t)))
        segs.append(pts)

    # sides of the centre square
    corners = {"nw": (lo, lo), "ne": (hi, lo), "se": (hi, hi), "sw": (lo, hi)}
    sides = {N_: ("nw", "ne"), E_: ("ne", "se"), S_: ("sw", "se"), W_: ("nw", "sw")}
    for bit, (c0, c1) in sides.items():
        if not mask & bit:
            rope(corners[c0], corners[c1])
    # arms: ropes from corner posts to the tile edge (half span of a rope that
    # continues in the neighbour tile)
    ext = {N_: [((lo, lo), (lo, 0.0)), ((hi, lo), (hi, 0.0))],
           S_: [((lo, hi), (lo, 1.0)), ((hi, hi), (hi, 1.0))],
           E_: [((hi, lo), (1.0, lo)), ((hi, hi), (1.0, hi))],
           W_: [((lo, lo), (0.0, lo)), ((lo, hi), (0.0, hi))]}
    for bit, lst in ext.items():
        if mask & bit:
            for a, b in lst:
                rope(a, b, 0.0, 0.5)
    for pts in segs:
        d.line(pts, fill=darken(ROPE, 0.35) + (255,), width=int(1.7 * S), joint="curve")
        d.line([(x, y - 0.3 * S) for x, y in pts], fill=ROPE + (255,), width=int(1.0 * S), joint="curve")
    posts = sorted(corners.values(), key=lambda p: p[0] + p[1])
    for uu, vv in posts:
        b = P(uu, vv, 0)
        t = P(uu, vv, 8.5)
        d.ellipse([b[0] - 1.7 * S, b[1] - 0.9 * S, b[0] + 1.7 * S, b[1] + 0.9 * S], fill=(60, 50, 40, 160))
        d.rectangle([t[0] - 0.85 * S, t[1], b[0] + 0.85 * S, b[1]], fill=shade(BRASS, 0.7) + (255,))
        d.rectangle([t[0] - 0.85 * S, t[1], b[0] + 0.0 * S, b[1]], fill=BRASS + (255,))
        d.ellipse([t[0] - 1.4 * S, t[1] - 1.4 * S, t[0] + 1.4 * S, t[1] + 1.4 * S], fill=shade(BRASS, 0.75) + (255,))
        d.ellipse([t[0] - 1.1 * S, t[1] - 1.3 * S, t[0] + 0.6 * S, t[1] + 0.4 * S], fill=lighten(BRASS, 0.35) + (255,))
    return down(img, (TW, TH + extra))


# =============================================================== ui
def cursor(ok):
    fill = (80, 220, 120, 90) if ok else (235, 50, 50, 130)
    line = (120, 255, 150, 230) if ok else (255, 90, 90, 245)
    img = Image.new("RGBA", (TW * S, TH * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img, "RGBA")
    i = 1.2 * S
    pts = [(32 * S, i * 0.5), (64 * S - i, 16 * S), (32 * S, 32 * S - i * 0.5), (i, 16 * S)]
    d.polygon(pts, fill=fill)
    d.line(pts + [pts[0]], fill=line, width=int(1.3 * S), joint="curve")
    return down(img, (TW, TH))


GOLD = rgb("f2c14e")
RED = rgb("d8453a")
CREAM = rgb("fff4dc")
TEAL = rgb("2f9e9a")
WOOD = rgb("c8955a")
WOOD_D = rgb("8a5a34")


def entrance():
    sp = Sprite(1, 1, H=150, seed=3)
    y0, y1 = 0.42, 0.58
    sp.sh_prism([(0.0, y0), (1.0, y0), (1.0, y1), (0.0, y1)], 90, a=200)
    for x0, x1 in ((0.02, 0.2), (0.8, 0.98)):
        z = 0
        k = 0
        sp.box(x0 - 0.02, y0 - 0.02, x1 + 0.02, y1 + 0.02, 0, 6, rgb("b9a888"), top=rgb("d8cbb0"))
        z = 6
        while z < 62:
            zt = min(62, z + 14)
            sp.box(x0, y0, x1, y1, z, zt, CREAM if k % 2 == 0 else RED, rim=False)
            z = zt
            k += 1
        sp.box(x0 - 0.02, y0 - 0.02, x1 + 0.02, y1 + 0.02, 62, 67, GOLD)
    # lintel
    sp.box(0.0, y0 + 0.01, 1.0, y1 - 0.01, 67, 77, TEAL, top=lighten(TEAL, 0.25))
    # arched sign board in plane y = y1 (faces +y)
    yf = y1 - 0.01 + 0.002
    arch = []
    for i in range(17):
        a = PI * i / 16
        arch.append((0.5 - 0.46 * math.cos(a), yf, 77 + 30 * math.sin(a)))
    sp.poly([(0.04, yf, 77)] + arch + [(0.96, yf, 77)], GOLD, n=(0, 1, 0))
    inner = [(0.5 - 0.4 * math.cos(PI * i / 16), yf + 0.001, 79 + 24 * math.sin(PI * i / 16)) for i in range(17)]
    sp.poly(inner, rgb("e2483d"), n=(0, 1, 0))
    # stars / bulbs on the arch
    for i in range(1, 16, 2):
        a = PI * i / 16
        c = sp.P(0.5 - 0.43 * math.cos(a), yf + 0.002, 77 + 27 * math.sin(a))
        sp.ell(c[0], c[1], 1.1 * S, 1.1 * S, rgb("fff6c0"))
        sp.glow2(c[0], c[1], 3, rgb("ffe9a0"), alpha=120)
    # little banner figures: three coloured flags inside the arch
    for k, col in enumerate((rgb("4fa7e8"), rgb("f5d04a"), rgb("6cc46a"))):
        c = sp.P(0.32 + k * 0.18, yf + 0.003, 90)
        sp.poly2([(c[0] - 2.5 * S, c[1] - 4 * S), (c[0] + 2.5 * S, c[1] - 4 * S), (c[0] + 2.5 * S, c[1] + 2 * S),
                  (c[0], c[1] + 4 * S), (c[0] - 2.5 * S, c[1] + 2 * S)], col)
    # finials with flags
    for x in (0.11, 0.89):
        sp.line((x, 0.5, 67), (x, 0.5, 98 if x < 0.5 else 92), rgb("8a8a96"), 0.9)
        t = sp.P(x, 0.5, 98 if x < 0.5 else 92)
        sp.poly2([(t[0], t[1]), (t[0] + 8 * S, t[1] + 2.5 * S), (t[0], t[1] + 5 * S)], RED if x < 0.5 else rgb("4fa7e8"))
        sp.ball(x, 0.5, 67, 2.6, GOLD)
    return crop_top([sp.finalize()])[0]


# =============================================================== icons (2D)
def icon_burger(sp, cx, cy, s=1.0):
    k = S * s
    sp.D().chord([cx - 7 * k, cy - 8 * k, cx + 7 * k, cy + 2 * k], 180, 360, fill=rgb("e9a04a") + (255,))
    for dx in (-3, 0, 3):
        sp.ell(cx + dx * k, cy - 4.5 * k, 0.5 * k, 0.35 * k, rgb("fff2c8"))
    sp.D().rectangle([cx - 7.5 * k, cy - 3 * k, cx + 7.5 * k, cy - 1.6 * k], fill=rgb("6cc46a") + (255,))
    sp.D().rounded_rectangle([cx - 7 * k, cy - 1.8 * k, cx + 7 * k, cy + 1.2 * k], radius=1.4 * k,
                             fill=rgb("7a3a22") + (255,))
    sp.D().rectangle([cx - 7.2 * k, cy + 0.8 * k, cx + 7.2 * k, cy + 1.8 * k], fill=rgb("ffd34d") + (255,))
    sp.D().chord([cx - 7 * k, cy - 1 * k, cx + 7 * k, cy + 5 * k], 0, 180, fill=rgb("e0963e") + (255,))


def icon_drink(sp, cx, cy, s=1.0):
    k = S * s
    sp.line2([(cx + 1 * k, cy - 6 * k), (cx + 4 * k, cy - 12 * k)], rgb("ff5a6a"), 1.2 * s)
    sp.poly2([(cx - 5 * k, cy - 6 * k), (cx + 5 * k, cy - 6 * k), (cx + 3.6 * k, cy + 7 * k),
              (cx - 3.6 * k, cy + 7 * k)], rgb("4fa7e8"))
    sp.poly2([(cx - 4.4 * k, cy - 1 * k), (cx + 4.4 * k, cy - 1 * k), (cx + 4.0 * k, cy + 2.5 * k),
              (cx - 4.0 * k, cy + 2.5 * k)], rgb("ffffff"))
    sp.D().rounded_rectangle([cx - 6 * k, cy - 8 * k, cx + 6 * k, cy - 5.6 * k], radius=k, fill=rgb("e9eef6") + (255,))


def icon_cone(sp, cx, cy, s=1.0):
    k = S * s
    sp.poly2([(cx - 5 * k, cy - 2 * k), (cx + 5 * k, cy - 2 * k), (cx, cy + 10 * k)], rgb("e2a85a"))
    for t in (-2, 1, 4):
        sp.line2([(cx - 4 * k + t * 0.4 * k, cy - 1 * k + t * k), (cx + 4 * k - t * 0.4 * k, cy - 1 * k + t * k)],
                 rgb("b77a3a"), 0.5 * s)
    sp.ell(cx, cy - 4 * k, 5.6 * k, 4.4 * k, rgb("ff9ec4"))
    sp.ell(cx - 1.2 * k, cy - 8.5 * k, 4.2 * k, 3.6 * k, rgb("fff1d6"))
    sp.ell(cx - 2 * k, cy - 9.6 * k, 1.4 * k, 1.0 * k, rgb("ffffff"))
    sp.ell(cx + 0.6 * k, cy - 12.6 * k, 1.4 * k, 1.4 * k, rgb("e8384a"))


def icon_star(sp, cx, cy, s=1.0, col=None):
    k = S * s
    pts = []
    for i in range(10):
        a = -PI / 2 + PI * i / 5
        r = 7 * k if i % 2 == 0 else 3 * k
        pts.append((cx + math.cos(a) * r, cy + math.sin(a) * r))
    sp.poly2(pts, col or rgb("ffd34d"))


def sign_board(sp, cx, cy, w, h, col, border):
    sp.D().rounded_rectangle([cx - w * S, cy - h * S, cx + w * S, cy + h * S], radius=3 * S,
                             fill=border + (255,))
    sp.D().rounded_rectangle([cx - (w - 1.2) * S, cy - (h - 1.2) * S, cx + (w - 1.2) * S, cy + (h - 1.2) * S],
                             radius=2.4 * S, fill=col + (255,))


# =============================================================== shops
def stall(stripe_a, stripe_b, wall, roof, icon, board=None, extra=None):
    sp = Sprite(1, 1, H=140, seed=4)
    x0, y0, x1, y1 = 0.16, 0.18, 0.84, 0.76
    sp.sh_prism([(x0, y0), (x1, y0), (x1, y1 + 0.2), (x0, y1 + 0.2)], 40, a=210)
    # stone pad
    sp.use("ground")
    sp.poly([(0.08, 0.1, 0), (0.92, 0.1, 0), (0.92, 0.95, 0), (0.08, 0.95, 0)], rgb("cbbd9e"), flat=True)
    sp.poly([(0.11, 0.13, 0), (0.89, 0.13, 0), (0.89, 0.92, 0), (0.11, 0.92, 0)], rgb("e0d3b6"), flat=True)
    sp.use("obj")
    sp.box(x0, y0, x1, y1, 0, 32, wall, top=roof)
    # wainscot
    sp.poly([(x0, y1 + 0.002, 0), (x1, y1 + 0.002, 0), (x1, y1 + 0.002, 8), (x0, y1 + 0.002, 8)], darken(wall, 0.18),
            n=(0, 1, 0))
    sp.poly([(x1 + 0.002, y1, 0), (x1 + 0.002, y0, 0), (x1 + 0.002, y0, 8), (x1 + 0.002, y1, 8)], darken(wall, 0.18),
            n=(1, 0, 0))
    # serving hatch with goods inside
    yf = y1 + 0.003
    sp.poly([(0.26, yf, 11), (0.74, yf, 11), (0.74, yf, 25), (0.26, yf, 25)], rgb("4a3436"), n=(0, 1, 0), flat=True)
    rng = random.Random(hash(stripe_a) % 1000)
    for i in range(5):
        c = sp.P(0.31 + i * 0.095, yf, 17)
        sp.ell(c[0], c[1], 1.3 * S, 1.6 * S, rng.choice([stripe_a, stripe_b, rgb("ffd34d"), rgb("ffffff")]))
    sp.box(0.22, y1, 0.78, y1 + 0.08, 9, 11.5, WOOD, top=lighten(WOOD, 0.2))
    # side window on +x face
    xf = x1 + 0.003
    sp.poly([(xf, 0.62, 14), (xf, 0.34, 14), (xf, 0.34, 24), (xf, 0.62, 24)], rgb("9ad0ee"), n=(1, 0, 0))
    sp.line((xf, 0.48, 14), (xf, 0.48, 24), shade(wall, 0.6), 0.6)
    # roof trim
    sp.box(x0 - 0.03, y0 - 0.03, x1 + 0.03, y1 + 0.03, 32, 35, stripe_b, top=lighten(roof, 0.1))
    # awning
    k = 6
    ax0, ax1 = 0.12, 0.88
    yo = y1 + 0.2
    for i in range(k):
        xa = ax0 + (ax1 - ax0) * i / k
        xb = ax0 + (ax1 - ax0) * (i + 1) / k
        col = stripe_a if i % 2 == 0 else stripe_b
        sp.poly([(xa, y1, 33), (xb, y1, 33), (xb, yo, 25), (xa, yo, 25)], col)
    sp.poly([(ax1, y1, 33), (ax1, yo, 25), (ax1, yo, 22), (ax1, y1, 30)], stripe_a, n=(1, 0, 0))
    for i in range(k):
        xm = ax0 + (ax1 - ax0) * (i + 0.5) / k
        c = sp.P(xm, yo, 25)
        col = stripe_a if i % 2 == 0 else stripe_b
        sp.D().pieslice([c[0] - 2.7 * S, c[1] - 2.4 * S, c[0] + 2.7 * S, c[1] + 2.8 * S], 0, 180,
                        fill=shade(col, 0.88) + (255,))
    # sign on the roof
    top = sp.P(0.5, 0.47, 35)
    sp.line2([(top[0] - 4 * S, top[1]), (top[0] - 4 * S, top[1] - 9 * S)], rgb("6a5a50"), 1.0)
    sp.line2([(top[0] + 4 * S, top[1] + 0 * S), (top[0] + 4 * S, top[1] - 9 * S)], rgb("6a5a50"), 1.0)
    if board:
        sign_board(sp, top[0], top[1] - 17 * S, 11, 9, board[0], board[1])
    icon(sp, top[0], top[1] - 17 * S)
    if extra:
        extra(sp)
    return crop_top([sp.finalize()])[0]


def balloons(sp):
    rng = random.Random(5)
    base = sp.P(0.84, 0.76, 30)
    cols = [rgb("ef5b5b"), rgb("4fa7e8"), rgb("f5d04a"), rgb("6cc46a"), rgb("c070e0")]
    pos = [(-3, -40), (4, -44), (9, -37), (1, -34), (-6, -33)]
    for (dx, dy), c in zip(pos, cols):
        bx, by = base[0] + dx * S, base[1] + dy * S
        sp.line2([(base[0], base[1]), (bx, by + 4 * S)], rgb("ffffff"), 0.4)
    for (dx, dy), c in zip(pos, cols):
        bx, by = base[0] + dx * S, base[1] + dy * S
        sp.ell(bx, by, 3.4 * S, 4.0 * S, shade(c, 0.8))
        sp.ell(bx - 0.4 * S, by - 0.5 * S, 2.9 * S, 3.4 * S, c)
        sp.ell(bx - 1.2 * S, by - 1.6 * S, 0.9 * S, 1.2 * S, lighten(c, 0.6))


def toilets():
    sp = Sprite(1, 1, H=140, seed=6)
    x0, y0, x1, y1 = 0.12, 0.14, 0.88, 0.78
    sp.sh_prism([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], 50, a=210)
    sp.use("ground")
    sp.poly([(0.06, 0.08, 0), (0.94, 0.08, 0), (0.94, 0.96, 0), (0.06, 0.96, 0)], rgb("cbbd9e"), flat=True)
    sp.poly([(0.09, 0.11, 0), (0.91, 0.11, 0), (0.91, 0.93, 0), (0.09, 0.93, 0)], rgb("e0d3b6"), flat=True)
    sp.use("obj")
    wall = rgb("f1e6d0")
    sp.box(x0, y0, x1, y1, 0, 34, wall)
    sp.poly([(x0, y1 + 0.002, 0), (x1, y1 + 0.002, 0), (x1, y1 + 0.002, 6), (x0, y1 + 0.002, 6)], rgb("8fb0c8"),
            n=(0, 1, 0))
    sp.poly([(x1 + 0.002, y1, 0), (x1 + 0.002, y0, 0), (x1 + 0.002, y0, 6), (x1 + 0.002, y1, 6)], rgb("8fb0c8"),
            n=(1, 0, 0))
    yf = y1 + 0.003
    for (a0, a1), col in (((0.2, 0.44), rgb("4f8fe0")), ((0.56, 0.8), rgb("ee7fae"))):
        sp.poly([(a0, yf, 0), (a1, yf, 0), (a1, yf, 22), (a0, yf, 22)], col, n=(0, 1, 0))
        sp.poly([(a0 + 0.03, yf + 0.001, 3), (a1 - 0.03, yf + 0.001, 3), (a1 - 0.03, yf + 0.001, 19),
                 (a0 + 0.03, yf + 0.001, 19)], lighten(col, 0.18), n=(0, 1, 0))
        k = sp.P(a1 - 0.05, yf, 10)
        sp.ell(k[0], k[1], 0.8 * S, 0.8 * S, GOLD)
        # pictogram above the door
        c = sp.P((a0 + a1) / 2, yf, 28)
        sp.ell(c[0], c[1] - 2.2 * S, 1.2 * S, 1.2 * S, col)
        if col[0] > 200:
            sp.poly2([(c[0], c[1] - 1 * S), (c[0] - 2.2 * S, c[1] + 2.6 * S), (c[0] + 2.2 * S, c[1] + 2.6 * S)], col)
        else:
            sp.D().rectangle([c[0] - 1.3 * S, c[1] - 0.8 * S, c[0] + 1.3 * S, c[1] + 2.6 * S], fill=col + (255,))
    # small high windows on +x face
    xf = x1 + 0.003
    for a0 in (0.24, 0.52):
        sp.poly([(xf, a0 + 0.2, 22), (xf, a0, 22), (xf, a0, 28), (xf, a0 + 0.2, 28)], rgb("9ad0ee"), n=(1, 0, 0))
    sp.box(x0 - 0.04, y0 - 0.04, x1 + 0.04, y1 + 0.04, 34, 37, rgb("4f8fe0"))
    sp.pyramid(x0 - 0.06, y0 - 0.06, x1 + 0.06, y1 + 0.06, 37, 58, rgb("5a9ad8"))
    # roof vent
    sp.box(0.46, 0.42, 0.56, 0.52, 52, 63, rgb("d6dde8"))
    return crop_top([sp.finalize()])[0]


def info_kiosk():
    sp = Sprite(1, 1, H=140, seed=7)
    cx = cy = 0.5
    sp.sh_circle(cx, cy, 0.34, a=210, height=40)
    sp.use("ground")
    sp.disc(cx, cy, 0, 0.44, rgb("cbbd9e"), segs=6)
    sp.disc(cx, cy, 0, 0.4, rgb("e0d3b6"), segs=6)
    sp.use("obj")
    sp.cyl(cx, cy, 0, 30, 0.3, segs=6, rot=PI / 6, colfn=lambda i: [rgb("f6efe0"), rgb("3f7fd8")][i % 2])
    # counter ring
    sp.cyl(cx, cy, 12, 14, 0.34, segs=6, rot=PI / 6, color=WOOD, cap=False)
    # map board on front
    c = sp.P(cx + 0.21, cy + 0.21, 22)
    sp.D().rectangle([c[0] - 4 * S, c[1] - 4 * S, c[0] + 4 * S, c[1] + 3 * S], fill=rgb("8fd08a") + (255,),
                     outline=rgb("6a5a50") + (255,), width=S)
    sp.line2([(c[0] - 3 * S, c[1] + 1 * S), (c[0] + 3 * S, c[1] - 2 * S)], rgb("e8d8a8"), 0.8)
    sp.cone(cx, cy, 30, 52, 0.44, segs=6, rot=PI / 6, colfn=lambda i: [rgb("3f7fd8"), rgb("5a98ea")][i % 2])
    sp.ball(cx, cy, 53, 2.2, GOLD)
    # "i" sign
    t = sp.P(cx, cy, 56)
    sp.line2([(t[0], t[1]), (t[0], t[1] - 6 * S)], rgb("8a8a96"), 1.0)
    sc = (t[0], t[1] - 13 * S)
    sp.ell(sc[0], sc[1], 7.4 * S, 7.4 * S, rgb("ffffff"))
    sp.ell(sc[0], sc[1], 6.2 * S, 6.2 * S, rgb("2f6fd0"))
    sp.ell(sc[0], sc[1] - 3.2 * S, 1.2 * S, 1.2 * S, rgb("ffffff"))
    sp.D().rectangle([sc[0] - 1 * S, sc[1] - 1.2 * S, sc[0] + 1 * S, sc[1] + 3.8 * S], fill=(255, 255, 255, 255))
    return crop_top([sp.finalize()])[0]


def ice_cream_extra(sp):
    pass


SHOPS = {
    "burger_stall": lambda: stall(rgb("e8463a"), rgb("ffd34d"), rgb("f6e9cf"), rgb("c9453a"), icon_burger,
                                  board=(rgb("fff4dc"), rgb("b0402e"))),
    "drink_stall": lambda: stall(rgb("3f8fe0"), rgb("ffffff"), rgb("eaf2f8"), rgb("3a78c0"), icon_drink,
                                 board=(rgb("fff4dc"), rgb("2f6fb0"))),
    "ice_cream": lambda: stall(rgb("ff8fbd"), rgb("ffffff"), rgb("fdeef2"), rgb("e87aa8"), icon_cone),
    "souvenir": lambda: stall(rgb("8e5ad8"), rgb("ffd34d"), rgb("f3ecf8"), rgb("7a4ac0"),
                              lambda sp, x, y: icon_star(sp, x, y), board=(rgb("6a3ab0"), rgb("ffd34d")),
                              extra=balloons),
    "toilets": toilets,
    "info_kiosk": info_kiosk,
}


# =============================================================== scenery
def scenery_sprite(draw, H=140, seed=0):
    sp = Sprite(1, 1, H=H, seed=seed)
    draw(sp)
    return crop_top([sp.finalize()])[0]


def flower_bed(sp):
    x0, y0, x1, y1 = 0.12, 0.12, 0.88, 0.88
    sp.sh_prism([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], 8, a=180)
    sp.box(x0, y0, x1, y1, 0, 7, rgb("c9b48e"), top=rgb("6a4a32"))
    sp.box(x0 + 0.06, y0 + 0.06, x1 - 0.06, y1 - 0.06, 6, 7.5, rgb("5a3e2a"), rim=False)
    sp.lines([(x0, y1, 7), (x1, y1, 7), (x1, y0, 7)], rgb("efe2c4"), 1.0)
    props.flowers(sp, x0 + 0.1, y0 + 0.1, x1 - 0.1, y1 - 0.1, 8, 34, seed=3)


def lamp_post(sp):
    x = y = 0.5
    green = rgb("2f5a4a")
    sp.sh_circle(x, y, 0.08, a=170, height=56)
    sp.cyl(x, y, 0, 5, 0.1, 0.08, color=green, segs=12)
    sp.beam((x, y, 4), (x, y, 50), 2.4, 1.8, green)
    a, b = sp.P(x, y, 4), sp.P(x, y, 50)
    sp.poly2([(a[0], a[1]), (a[0] + 1.2 * S, a[1]), (b[0] + 0.9 * S, b[1]), (b[0], b[1])], darken(green, 0.3))
    sp.cyl(x, y, 50, 52, 0.07, color=GOLD, segs=12)
    # lantern head
    c = sp.P(x, y, 58)
    sp.poly2([(c[0] - 3.6 * S, c[1] - 5 * S), (c[0] + 3.6 * S, c[1] - 5 * S), (c[0] + 2.6 * S, c[1] + 5 * S),
              (c[0] - 2.6 * S, c[1] + 5 * S)], green)
    sp.poly2([(c[0] - 2.6 * S, c[1] - 3.6 * S), (c[0] + 2.6 * S, c[1] - 3.6 * S), (c[0] + 1.8 * S, c[1] + 4 * S),
              (c[0] - 1.8 * S, c[1] + 4 * S)], rgb("fff0b0"))
    sp.ell(c[0], c[1], 1.2 * S, 2.4 * S, rgb("ffffff"))
    sp.poly2([(c[0] - 5 * S, c[1] - 5 * S), (c[0] + 5 * S, c[1] - 5 * S), (c[0], c[1] - 10 * S)], green)
    sp.ell(c[0], c[1] - 10.5 * S, 1.2 * S, 1.2 * S, GOLD)
    sp.glow2(c[0], c[1], 14, rgb("ffd88a"), alpha=170)


def bench(sp):
    iron = rgb("3a3a44")
    wood = rgb("c08a52")
    x0, x1 = 0.16, 0.84
    sp.sh_prism([(x0, 0.4), (x1, 0.4), (x1, 0.64), (x0, 0.64)], 14, a=180)
    for x in (x0 + 0.04, x1 - 0.04):
        sp.line((x, 0.62, 0), (x, 0.62, 8), iron, 1.2)
        sp.line((x, 0.44, 0), (x, 0.44, 18), iron, 1.2)
        sp.line((x, 0.44, 8), (x, 0.62, 8), iron, 1.0)
    # backrest slats
    for z in (11.5, 15.5):
        sp.box(x0, 0.42, x1, 0.46, z, z + 2.6, wood, rim=False)
    # seat slats
    for y in (0.47, 0.53, 0.59):
        sp.box(x0, y, x1, y + 0.045, 8, 9.6, wood, top=lighten(wood, 0.12), rim=False)
    for x in (x0 + 0.04, x1 - 0.04):
        sp.line((x, 0.62, 8), (x, 0.65, 11), iron, 1.0)


SCENERY = {
    "palm_tree": lambda: scenery_sprite(lambda sp: props.palm(sp, 0.5, 0.5, 1.0, seed=2), H=170),
    "fern": lambda: scenery_sprite(lambda sp: props.fern(sp, 0.5, 0.5, 1.0, seed=4)),
    "tiki_torch": lambda: scenery_sprite(lambda sp: props.tiki_torch(sp, 0.5, 0.5, 1.0, frame=0)),
    "jungle_rock": lambda: scenery_sprite(lambda sp: props.jungle_rock(sp, 0.5, 0.5, 1.0, seed=3)),
    "dead_tree": lambda: scenery_sprite(lambda sp: props.dead_tree(sp, 0.5, 0.5, 1.15, seed=6), H=170),
    "gravestone": lambda: scenery_sprite(lambda sp: props.gravestone(sp, 0.5, 0.45, 1.2, seed=2)),
    "spooky_lantern": lambda: scenery_sprite(lambda sp: props.lantern(sp, 0.45, 0.55, 1.0, frame=0)),
    "iron_fence": lambda: scenery_sprite(lambda sp: props.iron_fence(sp, (0.02, 0.5), (0.98, 0.5))),
    "flower_bed": lambda: scenery_sprite(flower_bed),
    "oak_tree": lambda: scenery_sprite(lambda sp: props.oak(sp, 0.5, 0.5, 1.0, seed=5), H=170),
    "lamp_post": lambda: scenery_sprite(lamp_post),
    "bench": lambda: scenery_sprite(bench),
}


# =============================================================== guests
GW, GH, GFOOT = 16, 26, 24
SKIN = rgb("f0c49c")
HAIR = rgb("5a3420")
PANTS = rgb("3e4a78")
SHOE = rgb("2a2430")
SHIRT_LIT = (255, 255, 255)
SHIRT_MID = (226, 228, 234)
SHIRT_DARK = (196, 198, 208)


def guest_frames(direction):
    """Returns (frames, shirt_overlays) for 'se' | 'sw' | 'ne' | 'nw'."""
    base_dir = {"se": "se", "sw": "se", "ne": "ne", "nw": "ne"}[direction]
    mirror = direction in ("sw", "nw")
    frames, overlays = [], []
    for f in range(4):
        img, msk = draw_guest(base_dir == "se", f)
        if mirror:
            img = img.transpose(Image.FLIP_LEFT_RIGHT)
            msk = msk.transpose(Image.FLIP_LEFT_RIGHT)
        im = down(img, (GW, GH))
        mk = down(msk, (GW, GH))
        a = np.asarray(im).astype(np.float32)
        m = np.asarray(mk).astype(np.float32) / 255.0
        ov = np.zeros_like(a)
        ov[..., :3] = 255
        ov[..., 3] = a[..., 3] * m
        frames.append(im)
        overlays.append(Image.fromarray(ov.astype(np.uint8), "RGBA"))
    return frames, overlays


def draw_guest(front, f):
    s = S
    img = Image.new("RGBA", (GW * s, GH * s), (0, 0, 0, 0))
    msk = Image.new("L", (GW * s, GH * s), 0)
    d = ImageDraw.Draw(img, "RGBA")
    dm = ImageDraw.Draw(msk)
    swing = [1.0, 0.0, -1.0, 0.0][f]
    bob = [0.0, -0.6, 0.0, -0.6][f]

    def E(cx, cy, rx, ry, col, shirt=False):
        box = [(cx - rx) * s, (cy - ry) * s, (cx + rx) * s, (cy + ry) * s]
        d.ellipse(box, fill=col + (255,))
        dm.ellipse(box, fill=255 if shirt else 0)

    def L(pts, col, w, shirt=False):
        xy = [(x * s, y * s) for x, y in pts]
        d.line(xy, fill=col + (255,), width=int(w * s), joint="curve")
        dm.line(xy, fill=255 if shirt else 0, width=int(w * s), joint="curve")
        for x, y in xy:
            r = w * s / 2
            d.ellipse([x - r, y - r, x + r, y + r], fill=col + (255,))
            dm.ellipse([x - r, y - r, x + r, y + r], fill=255 if shirt else 0)

    def R(x0, y0, x1, y1, col, rad=1.0, shirt=False):
        box = [x0 * s, y0 * s, x1 * s, y1 * s]
        d.rounded_rectangle(box, radius=rad * s, fill=col + (255,))
        dm.rounded_rectangle(box, radius=rad * s, fill=255 if shirt else 0)

    cx = 8.0
    # ground shadow (not part of the mask)
    d.ellipse([(cx - 4.2) * s, (GFOOT - 1.4) * s, (cx + 4.2) * s, (GFOOT + 1.2) * s], fill=(20, 30, 30, 70))
    hip = 16.6 + bob
    # legs: far leg first
    far_dx = -1.2 if front else 1.2
    for k, (lx, sw) in enumerate(((cx + far_dx, -swing), (cx - far_dx, swing))):
        col = darken(PANTS, 0.18) if k == 0 else PANTS
        foot = (lx + sw * 1.6, GFOOT - 0.6)
        L([(lx, hip), foot], col, 2.2)
        E(foot[0] + (0.5 if front else -0.5), foot[1] + 0.2, 1.4, 0.8, SHOE)
    # back arm (behind torso)
    sh_y = 11.4 + bob
    arm_far = cx + (3.0 if not front else -3.0)
    L([(arm_far, sh_y), (arm_far - swing * 1.3, sh_y + 4.6)], darken(SKIN, 0.12), 1.5)
    L([(arm_far, sh_y), (arm_far - swing * 0.5, sh_y + 2.0)], SHIRT_DARK, 1.9, shirt=True)
    # torso
    R(cx - 3.1, 10.4 + bob, cx + 3.1, 17.4 + bob, SHIRT_MID, 1.6, shirt=True)
    R(cx - 3.1, 10.4 + bob, cx + 1.0, 17.0 + bob, SHIRT_LIT, 1.6, shirt=True)
    R(cx + 1.6, 10.8 + bob, cx + 3.1, 17.2 + bob, SHIRT_DARK, 0.8, shirt=True)
    # belt
    R(cx - 3.0, 16.4 + bob, cx + 3.0, 17.6 + bob, darken(PANTS, 0.25), 0.4)
    # near arm
    arm_near = cx + (-3.0 if not front else 3.0)
    L([(arm_near, sh_y), (arm_near + swing * 1.3, sh_y + 4.6)], SKIN, 1.6)
    L([(arm_near, sh_y), (arm_near + swing * 0.5, sh_y + 2.0)], SHIRT_LIT if arm_near < cx else SHIRT_MID, 2.0,
      shirt=True)
    # neck + head
    R(cx - 0.8, 8.8 + bob, cx + 0.8, 10.8 + bob, darken(SKIN, 0.1), 0.4)
    hy = 6.6 + bob
    E(cx, hy, 3.1, 3.2, SKIN)
    if front:
        # hair cap + fringe, eyes looking down-right
        d.chord([(cx - 3.3) * s, (hy - 3.6) * s, (cx + 3.3) * s, (hy + 1.4) * s], 180, 360, fill=HAIR + (255,))
        dm.chord([(cx - 3.3) * s, (hy - 3.6) * s, (cx + 3.3) * s, (hy + 1.4) * s], 180, 360, fill=0)
        E(cx - 2.6, hy - 0.2, 0.9, 1.8, HAIR)
        E(cx + 0.4, hy + 0.5, 0.45, 0.6, (40, 30, 30))
        E(cx + 2.1, hy + 0.5, 0.45, 0.6, (40, 30, 30))
        E(cx + 1.4, hy + 2.0, 0.7, 0.3, darken(SKIN, 0.25))
        E(cx - 1.2, hy + 1.4, 0.7, 0.45, (246, 160, 150))
    else:
        E(cx, hy - 0.4, 3.3, 3.1, HAIR)
        E(cx - 2.9, hy + 0.6, 0.7, 1.0, darken(SKIN, 0.05))
        E(cx - 0.8, hy - 1.6, 1.2, 0.8, lighten(HAIR, 0.2))
    return img, msk


# =============================================================== packing
class Entry:
    def __init__(self, key, img, anchor, trim=True):
        self.key = key
        self.src = img
        self.anchor = anchor
        self.sw, self.sh = img.size
        bb = img.getchannel("A").getbbox() if trim else None
        if trim and bb:
            self.ox, self.oy = bb[0], bb[1]
            self.img = img.crop(bb)
        else:
            self.ox = self.oy = 0
            self.img = img
        self.trimmed = (self.img.size != img.size)
        self.w, self.h = self.img.size


def pack(groups, pad=2):
    """Shelf-pack groups (lists of entries kept on the same sheet).  Returns
    a list of sheets, each a list of (entry, x, y) plus its size."""
    entries = sorted([e for g in groups for e in g], key=lambda e: (-e.h, -e.w))
    group_of = {}
    for gi, g in enumerate(groups):
        for e in g:
            group_of[e.key] = gi
    sheets = []
    remaining = entries

    while remaining:
        placed, rest = [], []
        x = y = shelf_h = 0
        width = 0
        overflow_groups = set()
        for e in remaining:
            if e.w + pad > MAX_W:
                raise SystemExit(f"sprite {e.key} too wide")
            if x + e.w + pad > MAX_W:
                y += shelf_h + pad
                x = 0
                shelf_h = 0
            if y + e.h > MAX_H:
                overflow_groups.add(group_of[e.key])
                rest.append(e)
                continue
            placed.append((e, x, y))
            x += e.w + pad
            width = max(width, x)
            shelf_h = max(shelf_h, e.h)
        if overflow_groups:   # move whole groups to the next sheet
            keep = [(e, x, y) for e, x, y in placed if group_of[e.key] not in overflow_groups]
            moved = [e for e, _, _ in placed if group_of[e.key] in overflow_groups]
            # repack this sheet without the moved groups
            remaining_here = [e for e, _, _ in keep]
            placed = []
            x = y = shelf_h = 0
            width = 0
            for e in remaining_here:
                if x + e.w + pad > MAX_W:
                    y += shelf_h + pad
                    x = 0
                    shelf_h = 0
                placed.append((e, x, y))
                x += e.w + pad
                width = max(width, x)
                shelf_h = max(shelf_h, e.h)
            rest = sorted(rest + moved, key=lambda e: (-e.h, -e.w))
        height = y + shelf_h
        sheets.append((placed, width, height))
        remaining = rest
    return sheets


def pow2(n):
    p = 1
    while p < n:
        p *= 2
    return p


def write_sheets(groups, animations):
    os.makedirs(OUT, exist_ok=True)
    for fn in os.listdir(OUT):
        if fn.startswith("park") and (fn.endswith(".png") or fn.endswith(".json")):
            os.remove(os.path.join(OUT, fn))
    sheets = pack(groups)
    names = []
    multi = len(sheets) > 1
    for si, (placed, w, h) in enumerate(sheets):
        base = f"park-{si}" if multi else "park"
        W, H = w, h
        atlas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        frames = {}
        for e, x, y in placed:
            atlas.paste(e.img, (x, y))
            frames[e.key] = {
                "frame": {"x": x, "y": y, "w": e.w, "h": e.h},
                "rotated": False,
                "trimmed": e.trimmed,
                "spriteSourceSize": {"x": e.ox, "y": e.oy, "w": e.w, "h": e.h},
                "sourceSize": {"w": e.sw, "h": e.sh},
                "anchor": {"x": round(e.anchor[0], 6), "y": round(e.anchor[1], 6)},
            }
        anims = {k: v for k, v in animations.items() if all(f in frames for f in v)}
        data = {
            "frames": frames,
            "animations": anims,
            "meta": {
                "app": "parkfolk make_art.py",
                "version": "1.0",
                "image": base + ".png",
                "format": "RGBA8888",
                "size": {"w": W, "h": H},
                "scale": "1",
            },
        }
        if multi:
            data["meta"]["related_multi_packs"] = [f"park-{j}.json" for j in range(len(sheets)) if j != si]
        atlas.save(os.path.join(OUT, base + ".png"), optimize=True)
        with open(os.path.join(OUT, base + ".json"), "w") as fh:
            json.dump(data, fh, indent=1)
        names.append(base + ".json")
        print(f"wrote {base}.png {W}x{H} ({len(frames)} frames)")
    with open(os.path.join(OUT, "manifest.json"), "w") as fh:
        json.dump({"sheets": names}, fh, indent=1)
    return names


# =============================================================== main
def main():
    only = set(sys.argv[1:])
    groups = []
    animations = {}

    def add_group(entries):
        groups.append(entries)

    t = [Entry(f"terrain/grass/{i}", grass_tile(i), (0.5, 1.0), trim=False) for i in range(4)]
    t.append(Entry("terrain/water/0", water_tile(), (0.5, 1.0), trim=False))
    add_group(t)
    for kind, q in (("path", False), ("queue", True)):
        add_group([Entry(f"path/{kind}/{m}", path_tile(m, q), (0.5, 1.0), trim=False) for m in range(16)])
    add_group([Entry("ui/cursor_ok/0", cursor(True), (0.5, 1.0), trim=False),
               Entry("ui/cursor_bad/0", cursor(False), (0.5, 1.0), trim=False),
               Entry("ui/entrance/0", entrance(), (0.5, 1.0))])
    for key, fn in SCENERY.items():
        add_group([Entry(f"scenery/{key}/0", fn(), (0.5, 1.0))])
    for key, fn in SHOPS.items():
        add_group([Entry(f"shop/{key}/0", fn(), (0.5, 1.0))])
    for d in ("ne", "nw", "se", "sw"):
        frames, ovs = guest_frames(d)
        anc = (0.5, GFOOT / GH)
        add_group([Entry(f"guest/{d}/{i}", im, anc) for i, im in enumerate(frames)])
        add_group([Entry(f"guestshirt/{d}/{i}", im, anc) for i, im in enumerate(ovs)])
        animations[f"guest/{d}"] = [f"guest/{d}/{i}" for i in range(4)]
        animations[f"guestshirt/{d}"] = [f"guestshirt/{d}/{i}" for i in range(4)]
    for key in rides.RIDES:
        if only and key not in only:
            continue
        w, h, frames = rides.build_ride(key)
        anc = (w / (w + h), 1.0)
        add_group([Entry(f"ride/{key}/{i}", im, anc) for i, im in enumerate(frames)])
        animations[f"ride/{key}"] = [f"ride/{key}/{i}" for i in range(4)]
        print("ride", key, frames[0].size)
    write_sheets(groups, animations)


if __name__ == "__main__":
    main()
