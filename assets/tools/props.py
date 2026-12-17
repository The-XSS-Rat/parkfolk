"""Reusable prop drawers (trees, rocks, torches, fences...) that draw into a
Sprite at arbitrary world positions.  Used by 1x1 scenery sprites and as
decoration inside ride sprites."""
from __future__ import annotations

import math
import random

from gfx import PI, S, TAU, ZS, darken, lighten, lightf, mix, rgb, shade

# palette -------------------------------------------------------------------
LEAF = [rgb("3f8f3a"), rgb("4fa443"), rgb("5cb64c"), rgb("3a7f36")]
OAK = [rgb("3d8a3c"), rgb("4c9e45"), rgb("5fb454"), rgb("74c463")]
TRUNK = rgb("8a5a36")
PALM_TRUNK = rgb("a07444")
ROCK = rgb("a08470")
JUNGLE_ROCK = rgb("b0745a")
MOSS = rgb("5f9a3c")
DEAD = rgb("6a5a6e")
STONE_GREY = rgb("9a96a8")
IRON = rgb("3a3442")
FLAME = [rgb("ffd75a"), rgb("ff9a3a"), rgb("ff6a2a")]
GHOST_GREEN = rgb("a8ff7a")


def _frond(sp, base, ang, length, rise, droop, width, col, layer=None, segs=10, serrate=False):
    """A drooping leaf from world point base=(x,y,z) along world angle ang."""
    pts = []
    for i in range(segs + 1):
        t = i / segs
        x = base[0] + math.cos(ang) * length * t
        y = base[1] + math.sin(ang) * length * t
        z = base[2] + rise * t - droop * t * t
        pts.append(sp.P(x, y, z))
    left, right = [], []
    for i, (px, py) in enumerate(pts):
        t = i / segs
        a = pts[max(0, i - 1)]
        b = pts[min(segs, i + 1)]
        dx, dy = b[0] - a[0], b[1] - a[1]
        l = math.hypot(dx, dy) or 1
        nx, ny = -dy / l, dx / l
        w = math.sin(PI * min(1.0, t * 1.05)) ** 0.7 * width * S
        if serrate and i % 2 == 1:
            w *= 1.5
        left.append((px + nx * w, py + ny * w))
        right.append((px - nx * w, py - ny * w))
    # light side: leaves pointing towards light are brighter
    lit = 0.82 + 0.25 * max(0.0, (-math.cos(ang) + math.sin(ang)) / 1.41)
    c = shade(col, lit)
    sp.poly2(left + right[::-1], c, layer=layer)
    sp.poly2(left[: segs // 2 + 2] + pts[segs // 2 + 1::-1], lighten(c, 0.12), layer=layer)
    sp.line2(pts[: segs], darken(c, 0.25), 0.45, layer=layer)


def palm(sp, x, y, scale=1.0, seed=0, layer=None):
    rng = random.Random(seed)
    H = 50 * scale
    lean = (rng.uniform(0.02, 0.12), rng.uniform(-0.12, -0.02))
    n = 8
    pts = []
    for i in range(n + 1):
        t = i / n
        pts.append((x + lean[0] * t * t, y + lean[1] * t * t, H * t))
    sp.sh_circle(x + 0.05, y - 0.02, 0.16 * scale, a=170)
    sp.sh_circle(x + lean[0] + SHX(H), y + lean[1] + SHY(H), 0.38 * scale, a=150)
    for i in range(n):
        w0 = (4.2 - 1.6 * i / n) * scale
        w1 = (4.2 - 1.6 * (i + 1) / n) * scale
        sp.beam(pts[i], pts[i + 1], w0, w1, PALM_TRUNK, layer=layer)
    for i in range(1, n * 2):
        t = i / (n * 2)
        px = x + lean[0] * t * t
        py = y + lean[1] * t * t
        a = sp.P(px, py, H * t)
        w = (4.2 - 1.6 * t) * scale * S / 2
        sp.line2([(a[0] - w, a[1] + 0.6 * S), (a[0] + w * 0.2, a[1] - 0.3 * S), (a[0] + w, a[1] + 0.4 * S)],
                 darken(PALM_TRUNK, 0.3), 0.45, layer=layer)
    # trunk shading: darker right half
    for i in range(n):
        a, b = sp.P(*pts[i]), sp.P(*pts[i + 1])
        w = (4.2 - 1.6 * i / n) * scale * S / 2
        sp.poly2([(a[0] + w * 0.2, a[1]), (a[0] + w, a[1]), (b[0] + w * 0.8, b[1]), (b[0] + w * 0.2, b[1])],
                 darken(PALM_TRUNK, 0.22), layer=layer, alpha=150)
    crown = pts[-1]
    fronds = []
    k = 8
    off = rng.uniform(0, TAU)
    for i in range(k):
        ang = off + TAU * i / k + rng.uniform(-0.2, 0.2)
        fronds.append((math.cos(ang) + math.sin(ang), ang, rng.choice(LEAF)))
    fronds.sort()
    for _, ang, col in fronds:
        _frond(sp, crown, ang, 0.55 * scale * rng.uniform(0.85, 1.1), 9 * scale, 26 * scale, 4.0 * scale, col,
               layer=layer, serrate=True)
    for i in range(3):
        a = TAU * i / 3 + 0.4
        sp.ball(crown[0] + 0.06 * math.cos(a) * scale, crown[1] + 0.06 * math.sin(a) * scale, crown[2] - 3 * scale,
                1.9 * scale, rgb("6b4a2a"), layer=layer)
    # a few fronds in front of the coconuts
    for _, ang, col in fronds[-3:]:
        _frond(sp, crown, ang, 0.5 * scale, 8 * scale, 24 * scale, 3.4 * scale, lighten(col, 0.06), layer=layer,
               serrate=True)


def SHX(h):
    from gfx import SH_DIR
    return SH_DIR[0] * h / ZS


def SHY(h):
    from gfx import SH_DIR
    return SH_DIR[1] * h / ZS


def fern(sp, x, y, scale=1.0, seed=0, layer=None):
    rng = random.Random(seed)
    sp.sh_circle(x + 0.04, y - 0.02, 0.3 * scale, a=150)
    fr = []
    for i in range(11):
        ang = TAU * i / 11 + rng.uniform(-0.25, 0.25)
        fr.append((math.cos(ang) + math.sin(ang), ang, rng.choice(LEAF[:3])))
    fr.sort()
    for _, ang, col in fr:
        _frond(sp, (x, y, 1), ang, 0.36 * scale * rng.uniform(0.8, 1.1), 20 * scale, 22 * scale, 3.0 * scale,
               col, layer=layer, serrate=True)


def oak(sp, x, y, scale=1.0, seed=0, layer=None, palette=None):
    rng = random.Random(seed)
    pal = palette or OAK
    sp.sh_circle(x + 0.03, y - 0.01, 0.42 * scale, a=200, height=40 * scale)
    top = (x, y, 30 * scale)
    sp.beam((x, y, 0), top, 6 * scale, 4 * scale, TRUNK, layer=layer)
    a, b = sp.P(x, y, 0), sp.P(*top)
    sp.poly2([(a[0], a[1]), (a[0] + 3 * scale * S, a[1]), (b[0] + 2 * scale * S, b[1]), (b[0], b[1])],
             darken(TRUNK, 0.25), layer=layer, alpha=170)
    sp.beam((x, y, 18 * scale), (x + 0.12 * scale, y - 0.08 * scale, 30 * scale), 2.4 * scale, 1.5 * scale, TRUNK,
            layer=layer)
    cx, cy = sp.P(x, y, 44 * scale)
    blobs = [(-11, 4, 11, 0), (11, 4, 11, 0), (0, 7, 12, 0), (-7, -7, 11, 1), (8, -6, 11, 1),
             (0, -13, 10, 2), (-14, -3, 8, 1), (14, -2, 8, 1), (-4, 1, 10, 2), (5, -1, 9, 2), (1, -8, 7, 3)]
    for bx, by, r, tone in blobs:
        r2 = r * scale * rng.uniform(0.9, 1.08)
        sp.ball2(cx + bx * scale * S, cy + by * scale * S, r2, pal[tone], layer=layer)
    # leaf speckles
    for _ in range(int(26 * scale)):
        px = cx + rng.uniform(-20, 20) * scale * S
        py = cy + rng.uniform(-20, 12) * scale * S
        if ((px - cx) / (22 * scale * S)) ** 2 + ((py - cy + 3 * S) / (19 * scale * S)) ** 2 < 1:
            sp.ell(px, py, 1.1 * S, 0.8 * S, lighten(pal[3], 0.15) if py < cy - 4 * S else darken(pal[0], 0.1),
                   layer=layer, alpha=200)


def rock(sp, x, y, w, h, color, seed=0, layer=None, moss=None):
    """Faceted boulder; w,h in px."""
    rng = random.Random(seed)
    cx, cy = sp.P(x, y, 0)
    cy -= h * 0.45 * S
    n = 9
    pts = []
    for i in range(n):
        a = TAU * i / n + rng.uniform(-0.15, 0.15)
        rr = rng.uniform(0.82, 1.08)
        py = math.sin(a) * h * 0.5 * rr
        if py > 0:
            py *= 0.9
        pts.append((cx + math.cos(a) * w * 0.5 * rr * S, cy + py * S))
    sp.sh_circle(x + 0.05, y - 0.02, w / 64 * 1.1, a=170)
    sp.poly2(pts, shade(color, 0.62), layer=layer)
    mid = [(cx + (px - cx) * 0.86 - 1.2 * S, cy + (py - cy) * 0.82 - 1.4 * S) for px, py in pts]
    sp.poly2(mid, shade(color, 0.82), layer=layer)
    topf = [(cx + (px - cx) * 0.55 - 2.6 * S, cy + (py - cy) * 0.5 - 3.0 * S) for px, py in pts]
    sp.poly2(topf, color, layer=layer)
    hi = [(cx + (px - cx) * 0.25 - 3.6 * S, cy + (py - cy) * 0.22 - 4.2 * S) for px, py in pts]
    sp.poly2(hi, lighten(color, 0.15), layer=layer)
    if moss:
        for _ in range(4):
            mx = cx + rng.uniform(-w * 0.3, w * 0.15) * S
            my = cy - h * rng.uniform(0.2, 0.42) * S
            sp.ell(mx, my, rng.uniform(2, 3.5) * S, rng.uniform(1.2, 2) * S, moss, layer=layer)
            sp.ell(mx - 0.6 * S, my - 0.5 * S, 1.2 * S, 0.8 * S, lighten(moss, 0.2), layer=layer)


def jungle_rock(sp, x, y, scale=1.0, seed=0, layer=None):
    rock(sp, x + 0.12 * scale, y - 0.14 * scale, 20 * scale, 14 * scale, JUNGLE_ROCK, seed=seed + 1, layer=layer,
         moss=MOSS)
    rock(sp, x - 0.02, y + 0.06, 30 * scale, 22 * scale, JUNGLE_ROCK, seed=seed, layer=layer, moss=MOSS)
    rock(sp, x + 0.2 * scale, y + 0.16 * scale, 14 * scale, 9 * scale, darken(JUNGLE_ROCK, 0.05), seed=seed + 2,
         layer=layer, moss=MOSS)


def tiki_torch(sp, x, y, scale=1.0, frame=0, layer=None, hgt=40):
    H = hgt * scale
    sp.sh_circle(x, y, 0.08, a=150, height=H)
    sp.beam((x, y, 0), (x, y, H), 3.2 * scale, 2.6 * scale, rgb("c9a060"), layer=layer)
    a, b = sp.P(x, y, 0), sp.P(x, y, H)
    sp.poly2([(a[0], a[1]), (a[0] + 1.5 * scale * S, a[1]), (b[0] + 1.2 * scale * S, b[1]), (b[0], b[1])],
             rgb("9c7440"), layer=layer)
    for k in range(1, 5):
        p = sp.P(x, y, H * k / 5)
        sp.line2([(p[0] - 1.6 * scale * S, p[1]), (p[0] + 1.6 * scale * S, p[1])], rgb("6e5030"), 0.6, layer=layer)
    # cup
    sp.cyl(x, y, H, H + 7 * scale, 0.05 * scale, 0.085 * scale, color=rgb("5a3a24"), segs=10, open_top=True,
           inner=rgb("2a1a10"), layer=layer)
    flame(sp, x, y, H + 6 * scale, scale, frame, layer=layer)


def flame(sp, x, y, z, scale=1.0, frame=0, layer=None, color=None):
    cx, cy = sp.P(x, y, z)
    flick = [0, 1, -1, 0.5][frame % 4]
    hgt = (12 + [0, 2, -1, 1][frame % 4]) * scale
    cols = color or FLAME
    for i, (c, k) in enumerate(zip(cols[::-1], (1.0, 0.72, 0.45))):
        w = 4.2 * scale * k
        h = hgt * k
        tipx = cx + flick * scale * S
        sp.poly2([(cx - w * S, cy), (cx - w * 0.7 * S, cy - h * 0.45 * S), (tipx, cy - h * S),
                  (cx + w * 0.7 * S, cy - h * 0.45 * S), (cx + w * S, cy), (cx, cy + w * 0.5 * S)], c, layer=layer)
    sp.glow2(cx, cy - hgt * 0.4 * S, 9 * scale, cols[1], alpha=150)


def dead_tree(sp, x, y, scale=1.0, seed=0, layer=None, color=DEAD):
    rng = random.Random(seed)
    sp.sh_circle(x + 0.04, y - 0.02, 0.2 * scale, a=170, height=40 * scale)
    base = sp.P(x, y, 0)

    def branch(px, py, ang, length, width, depth):
        ex = px + math.cos(ang) * length * S
        ey = py + math.sin(ang) * length * S
        dx, dy = ex - px, ey - py
        l = math.hypot(dx, dy) or 1
        nx, ny = -dy / l, dx / l
        w0, w1 = width * S / 2, width * 0.62 * S / 2
        sp.poly2([(px + nx * w0, py + ny * w0), (ex + nx * w1, ey + ny * w1), (ex - nx * w1, ey - ny * w1),
                  (px - nx * w0, py - ny * w0)], color, layer=layer)
        sp.poly2([(px + nx * w0 * 0.1, py), (ex + nx * w1 * 0.1, ey), (ex - nx * w1, ey - ny * w1),
                  (px - nx * w0, py - ny * w0)], darken(color, 0.25), layer=layer)
        if depth > 0:
            nb = 2 if depth < 3 else rng.choice([2, 3])
            for k in range(nb):
                spread = rng.uniform(0.35, 0.75) * (1 if k % 2 else -1)
                branch(ex, ey, ang + spread, length * rng.uniform(0.6, 0.75), width * 0.62, depth - 1)

    # roots
    for a in (-0.3, 0.3, PI * 0.5):
        sp.line2([(base[0], base[1] - 2 * S), (base[0] + math.cos(a) * 6 * scale * S,
                                               base[1] + abs(math.sin(a)) * 1.5 * S)], darken(color, 0.15),
                 1.6 * scale, layer=layer)
    branch(base[0], base[1], -PI / 2 + rng.uniform(-0.1, 0.1), 22 * scale, 5.5 * scale, 4)


def gravestone(sp, x, y, scale=1.0, seed=0, layer=None, tilt=0.0):
    rng = random.Random(seed)
    col = mix(STONE_GREY, rgb("8a86a0"), rng.random())
    w = 0.14 * scale
    th = 0.05 * scale
    hgt = 15 * scale
    sp.sh_prism([(x - w, y - th), (x + w, y - th), (x + w, y + th), (x - w, y + th)], hgt, a=170)
    # mound
    cx, cy = sp.P(x, y + 0.1 * scale, 0)
    sp.ell(cx, cy, 9 * scale * S, 3 * scale * S, rgb("5a4a40"), layer=layer)
    sp.ell(cx - 1 * S, cy - 0.6 * S, 7 * scale * S, 2 * scale * S, rgb("6e5a4c"), layer=layer)
    # slab: side (+x face) then front (+y face) with rounded top
    segs = 8
    front = [(x - w, y + th, 0), (x + w, y + th, 0)]
    for i in range(segs + 1):
        a = i / segs * PI
        front.append((x + w * math.cos(a), y + th, hgt + w * 64 * 0.5 * math.sin(a) * 0.9))
    side = [(x + w, y + th, 0), (x + w, y - th, 0), (x + w, y - th, hgt), (x + w, y + th, hgt)]
    sp.poly(side, col, n=(1, 0, 0), layer=layer)
    top = []
    for i in range(segs + 1):
        a = i / segs * PI
        top.append((x + w * math.cos(a), y - th, hgt + w * 64 * 0.5 * math.sin(a) * 0.9))
    for i in range(segs):
        q = [top[i], top[i + 1], front[2 + i + 1], front[2 + i]]
        sp.poly(q, col, n=(0, 0, 1), layer=layer)
    sp.poly(front, col, n=(0, 1, 0), layer=layer)
    # engraved cross
    c = sp.P(x, y + th, hgt * 0.75)
    dc = darken(col, 0.35)
    sp.line2([(c[0], c[1] - 3 * scale * S), (c[0], c[1] + 4 * scale * S)], dc, 0.9 * scale, layer=layer)
    sp.line2([(c[0] - 2.4 * scale * S, c[1] - 1 * scale * S), (c[0] + 2.4 * scale * S, c[1] - 1 * scale * S)], dc,
             0.9 * scale, layer=layer)
    # moss crack
    sp.ell(c[0] - 3 * S, c[1] + 6 * S, 2 * S, 1 * S, rgb("6f8a4a"), layer=layer, alpha=200)


def lantern(sp, x, y, scale=1.0, frame=0, layer=None, glow_col=GHOST_GREEN, post=IRON, hgt=44):
    H = hgt * scale
    sp.sh_circle(x, y, 0.07, a=150, height=H)
    sp.cyl(x, y, 0, 4 * scale, 0.09 * scale, 0.07 * scale, color=post, segs=10, layer=layer)
    sp.beam((x, y, 3), (x, y, H), 2.2 * scale, 1.6 * scale, post, layer=layer)
    # curled arm
    arm_end = (x + 0.16 * scale, y - 0.16 * scale, H - 2 * scale)
    sp.lines([(x, y, H - 6 * scale), (x + 0.06, y - 0.06, H + 1 * scale), arm_end], post, 1.2 * scale, layer=layer)
    lx, ly, lz = arm_end[0], arm_end[1], arm_end[2] - 4 * scale
    sp.line((lx, ly, arm_end[2]), (lx, ly, lz), post, 0.7, layer=layer)
    bright = [1.0, 0.75, 0.95, 0.55][frame % 4]
    gc = mix(darken(glow_col, 0.5), glow_col, bright)
    sp.box(lx - 0.05 * scale, ly - 0.05 * scale, lx + 0.05 * scale, ly + 0.05 * scale, lz - 10 * scale, lz - 1 * scale,
           gc, top=post, rim=False, layer=layer)
    c = sp.P(lx, ly, lz - 5 * scale)
    sp.ell(c[0], c[1], 1.4 * S, 2.6 * S, lighten(gc, 0.5), layer=layer)
    sp.pyramid(lx - 0.07 * scale, ly - 0.07 * scale, lx + 0.07 * scale, ly + 0.07 * scale, lz - 1 * scale,
               lz + 4 * scale, post, layer=layer)
    sp.glow2(c[0], c[1], 13 * scale, glow_col, alpha=int(170 * bright))


def iron_fence(sp, p0, p1, hgt=14, spacing=0.11, color=IRON, layer=None, posts_every=4):
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    length = math.hypot(dx, dy)
    n = max(1, int(length / spacing))
    hi = lighten(color, 0.3)
    sp.sh_line((p0[0], p0[1], hgt * 0.5), (p1[0], p1[1], hgt * 0.5), 2, a=120)
    sp.line((p0[0], p0[1], hgt * 0.35), (p1[0], p1[1], hgt * 0.35), color, 0.8, layer=layer)
    sp.line((p0[0], p0[1], hgt * 0.8), (p1[0], p1[1], hgt * 0.8), color, 0.8, layer=layer)
    for i in range(n + 1):
        t = i / n
        x, y = p0[0] + dx * t, p0[1] + dy * t
        big = i % posts_every == 0
        h = hgt * (1.15 if big else 1.0)
        sp.line((x, y, 0), (x, y, h), color, 1.3 if big else 0.7, layer=layer)
        tip = sp.P(x, y, h)
        sp.poly2([(tip[0] - 1.1 * S, tip[1] + 0.5 * S), (tip[0], tip[1] - 2.2 * S), (tip[0] + 1.1 * S, tip[1] + 0.5 * S)],
                 hi if big else color, layer=layer)
        if big:
            sp.ball(x, y, h + 0.5, 1.2, hi, layer=layer, hl=False)


def flowers(sp, x0, y0, x1, y1, z, n, seed=0, layer=None, palette=None):
    rng = random.Random(seed)
    pal = palette or [rgb("ff6b8a"), rgb("ffd34d"), rgb("ffffff"), rgb("b07cff"), rgb("ff8f3d"), rgb("ff4d6a")]
    pts = [(rng.uniform(x0, x1), rng.uniform(y0, y1)) for _ in range(n)]
    pts.sort(key=lambda p: p[0] + p[1])
    for px, py in pts:
        c = sp.P(px, py, z)
        sp.ell(c[0] + 1.2 * S, c[1] + 0.6 * S, 1.6 * S, 1.0 * S, rgb("3f8a3a"), layer=layer)
        col = rng.choice(pal)
        sp.ell(c[0], c[1] - 1.5 * S, 1.5 * S, 1.3 * S, darken(col, 0.15), layer=layer)
        sp.ell(c[0] - 0.3 * S, c[1] - 1.8 * S, 1.0 * S, 0.9 * S, col, layer=layer)
        sp.ell(c[0] - 0.2 * S, c[1] - 1.7 * S, 0.4 * S, 0.4 * S, rgb("fff2a0"), layer=layer)


def person_head(sp, cx, cy, scale=1.0, seed=0, layer=None, arms_up=False):
    """Tiny rider head+shoulders at canvas point (cx,cy) = shoulder centre."""
    rng = random.Random(seed)
    shirt = rng.choice([rgb("e8504a"), rgb("4a8ae8"), rgb("f2c14a"), rgb("5ec46a"), rgb("c070e0"), rgb("f08a3a")])
    skin = rng.choice([rgb("f1c7a0"), rgb("d9a27a"), rgb("a86e4a"), rgb("ffd9b8")])
    hair = rng.choice([rgb("3a2418"), rgb("7a4a22"), rgb("e0b050"), rgb("1e1a1a"), rgb("a04020")])
    s = scale * S
    if arms_up:
        sp.line2([(cx - 2.2 * s, cy), (cx - 3.2 * s, cy - 5 * s)], skin, 0.9 * scale, layer=layer)
        sp.line2([(cx + 2.2 * s, cy), (cx + 3.2 * s, cy - 5 * s)], skin, 0.9 * scale, layer=layer)
    sp.ell(cx, cy + 0.6 * s, 2.6 * s, 1.8 * s, shirt, layer=layer)
    sp.ell(cx, cy - 2.4 * s, 1.9 * s, 1.9 * s, skin, layer=layer)
    sp.D(layer).chord([cx - 2.0 * s, cy - 4.5 * s, cx + 2.0 * s, cy - 0.6 * s], 180, 360, fill=hair + (255,))
