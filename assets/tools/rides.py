"""Ride sprites: 4 animation frames each.  Each builder returns a list of 4
PIL images (already downsampled, sharing one size)."""
from __future__ import annotations

import math
import random

import props
from gfx import (PI, S, TAU, VIEW, ZS, Sprite, catmull_closed, crop_top, darken, dot, lighten, lightf, mix, norm,
                 resample_closed, rgb, shade)

STONE = rgb("ddd0b6")
STONE_D = rgb("b9a888")
CREAM = rgb("fff4dc")
GOLD = rgb("f2c14e")
RED = rgb("d8453a")
NAVY = rgb("2f3f6e")
WOOD = rgb("c8955a")
WOOD_D = rgb("8a5a34")
STEEL = rgb("e9ecf2")
RAINBOW = [rgb("ef5b5b"), rgb("f59a3c"), rgb("f5d04a"), rgb("6cc46a"), rgb("4fa7e8"), rgb("9b78e0")]


def plaza_disc(sp, cx, cy, r, col=STONE, border=STONE_D, rings=2):
    sp.use("ground")
    sp.disc(cx, cy, 0, r, border, segs=48)
    sp.disc(cx, cy, 0, r - 0.07, col, segs=48)
    for k in range(1, rings + 1):
        sp.ring(cx, cy, 0, (r - 0.07) * k / (rings + 1), darken(col, 0.07), 0.6, segs=48)
    for k in range(16):
        a = TAU * k / 16
        r0 = (r - 0.07) / (rings + 1)
        sp.line((cx + r0 * math.cos(a), cy + r0 * math.sin(a), 0),
                (cx + (r - 0.07) * math.cos(a), cy + (r - 0.07) * math.sin(a), 0), darken(col, 0.06), 0.5)
    sp.use("obj")


def plaza_diamond(sp, inset=0.06, col=STONE, border=STONE_D, grid=0.5, x0=0, y0=0, x1=None, y1=None):
    x1 = sp.w if x1 is None else x1
    y1 = sp.h if y1 is None else y1
    sp.use("ground")
    sp.poly([(x0 + inset, y0 + inset, 0), (x1 - inset, y0 + inset, 0), (x1 - inset, y1 - inset, 0),
             (x0 + inset, y1 - inset, 0)], border, flat=True)
    i2 = inset + 0.06
    sp.poly([(x0 + i2, y0 + i2, 0), (x1 - i2, y0 + i2, 0), (x1 - i2, y1 - i2, 0), (x0 + i2, y1 - i2, 0)], col, flat=True)
    if grid:
        gc = darken(col, 0.06)
        k = x0 + grid
        while k < x1 - 0.01:
            sp.line((k, y0 + i2, 0), (k, y1 - i2, 0), gc, 0.5)
            k += grid
        k = y0 + grid
        while k < y1 - 0.01:
            sp.line((x0 + i2, k, 0), (x1 - i2, k, 0), gc, 0.5)
            k += grid
    sp.use("obj")


# ============================================================== carousel
HORSE_COLS = [rgb("f6f0e4"), rgb("b46a3c"), rgb("c4c2cc"), rgb("5a4a50"), rgb("eac27a"), rgb("f6f0e4"),
              rgb("8c5a3a"), rgb("d8d4dc")]
SADDLES = [RED, rgb("3f7fd8"), rgb("4caf50"), rgb("9b5de5")]


def horse2d(sp, cx, cy, facing, col, saddle):
    s = S
    f = facing
    dark = shade(col, 0.72)
    # legs (galloping pose)
    for lx, ang in ((-4.5, 0.5), (-2.5, -0.3), (3.0, 0.6), (5.0, -0.4)):
        x0 = cx + lx * f * s
        y0 = cy + 1.8 * s
        x1 = x0 + math.sin(ang) * 2.6 * f * s
        y1 = y0 + 3.6 * s
        sp.line2([(x0, y0), (x1, y1), (x1 + 1.2 * f * s * (1 if ang > 0 else -0.3), y1 + 1.0 * s)], dark, 1.1)
    # tail
    sp.line2([(cx - 6.5 * f * s, cy - 0.5 * s), (cx - 9 * f * s, cy + 1.5 * s), (cx - 9.5 * f * s, cy + 4 * s)],
             darken(col, 0.4), 1.3)
    # body
    sp.ell(cx, cy, 7.2 * s, 3.4 * s, dark)
    sp.ell(cx - 0.4 * f * s, cy - 0.5 * s, 6.6 * s, 2.7 * s, col)
    # neck + head
    nx = cx + 5.2 * f * s
    sp.poly2([(nx - 1.8 * f * s, cy - 1 * s), (nx + 0.6 * f * s, cy - 7.5 * s), (nx + 3.4 * f * s, cy - 7.6 * s),
              (nx + 2.2 * f * s, cy + 0.5 * s)], col)
    sp.poly2([(nx + 1.2 * f * s, cy - 8.6 * s), (nx + 6.4 * f * s, cy - 6.2 * s), (nx + 6.0 * f * s, cy - 4.2 * s),
              (nx + 2.4 * f * s, cy - 5.0 * s)], col)
    sp.line2([(nx + 0.2 * f * s, cy - 7.8 * s), (nx - 1.6 * f * s, cy - 2.5 * s)], darken(col, 0.45), 1.2)  # mane
    sp.ell(nx + 3.8 * f * s, cy - 6.6 * s, 0.5 * s, 0.5 * s, (30, 24, 30))
    # saddle
    sp.ell(cx - 0.5 * f * s, cy - 2.4 * s, 3.0 * s, 1.5 * s, saddle)
    sp.ell(cx - 0.8 * f * s, cy - 2.9 * s, 1.6 * s, 0.6 * s, lighten(saddle, 0.3))


def carousel(f):
    sp = Sprite(3, 3, H=240, seed=11)
    cx = cy = 1.5
    rot = f * (TAU / 8) / 4
    plaza_disc(sp, cx, cy, 1.48, rings=2)
    sp.sh_circle(cx + 0.06, cy - 0.04, 1.4, a=210, height=20)
    # platform
    sp.cyl(cx, cy, 0, 7, 1.36, color=RED, segs=48, cap=False)
    sp.cyl(cx, cy, 7, 10, 1.36, color=GOLD, segs=48, cap=False)
    sp.disc(cx, cy, 10, 1.36, rgb("f3e2c0"), flat=False, segs=48)
    for k in range(16):
        a = rot + TAU * k / 16
        sp.line((cx + 0.25 * math.cos(a), cy + 0.25 * math.sin(a), 10),
                (cx + 1.34 * math.cos(a), cy + 1.34 * math.sin(a), 10), rgb("d9c49c"), 0.6)
    sp.ring(cx, cy, 10, 1.36, lighten(GOLD, 0.3), 0.8, segs=48)
    # posts on rim
    items = []
    for i in range(8):
        a = rot + TAU * i / 8
        hx, hy = cx + 0.98 * math.cos(a), cy + 0.98 * math.sin(a)
        bob = 6 * math.sin(i * PI / 2 + f * PI / 2)
        items.append((hx + hy, "horse", (hx, hy, a, bob, i)))
    items.append((cx + cy, "column", None))
    items.sort(key=lambda t: t[0])
    for _, kind, data in items:
        if kind == "column":
            sp.cyl(cx, cy, 10, 84, 0.24, color=CREAM, segs=16, rot=rot,
                   colfn=lambda i: [rgb("f6e7c8"), rgb("8fd0e8"), rgb("f6e7c8"), GOLD][i % 4])
            for z in (22, 50, 76):
                sp.cyl(cx, cy, z, z + 3, 0.26, color=GOLD, segs=16, cap=False)
        else:
            hx, hy, a, bob, i = data
            sp.line((hx, hy, 10), (hx, hy, 82), darken(GOLD, 0.1), 1.3)
            sp.line((hx - 0.01, hy + 0.01, 10), (hx - 0.01, hy + 0.01, 82), lighten(GOLD, 0.45), 0.5)
            p = sp.P(hx, hy, 30 + bob)
            dx = (-math.sin(a) - math.cos(a))
            facing = 1 if dx >= 0 else -1
            horse2d(sp, p[0], p[1], facing, HORSE_COLS[i], SADDLES[i % 4])
    # roof: valance + striped cone
    stripes = lambda i: RED if i % 2 == 0 else CREAM
    sp.cyl(cx, cy, 80, 92, 1.47, color=RED, segs=32, rot=rot, colfn=stripes, cap=False)
    # scallops
    for i in range(32):
        a = rot + TAU * (i + 0.5) / 32
        if math.cos(a) + math.sin(a) < -0.15:
            continue
        p = sp.P(cx + 1.47 * math.cos(a), cy + 1.47 * math.sin(a), 80)
        col = stripes(i)
        sp.D().pieslice([p[0] - 4.2 * S, p[1] - 3.2 * S, p[0] + 4.2 * S, p[1] + 3.6 * S], 0, 180,
                        fill=shade(col, lightf((math.cos(a), math.sin(a), 0))) + (255,))
    sp.cone(cx, cy, 92, 136, 1.56, segs=32, rot=rot, colfn=stripes)
    sp.ring(cx, cy, 92, 1.5, GOLD, 1.2, segs=48, front_only=True)
    # lights on valance
    for i in range(24):
        a = rot * 0 + TAU * i / 24
        if math.cos(a) + math.sin(a) < 0:
            continue
        on = (i + f) % 2 == 0
        p = (cx + 1.49 * math.cos(a), cy + 1.49 * math.sin(a), 86)
        c = sp.P(*p)
        sp.ell(c[0], c[1], 1.1 * S, 1.1 * S, rgb("fff6c0") if on else rgb("f0c060"))
        if on:
            sp.glow(*p, 4, rgb("ffe9a0"), alpha=140)
    # finial + flag
    sp.line((cx, cy, 134), (cx, cy, 156), darken(GOLD, 0.2), 1.2)
    sp.ball(cx, cy, 136, 3.2, GOLD)
    t = sp.P(cx, cy, 156)
    wave = [0, 1.2, 0, -1.2][f]
    sp.poly2([(t[0], t[1]), (t[0] + 11 * S, t[1] + (2.5 + wave) * S), (t[0], t[1] + 5 * S)], rgb("3f7fd8"))
    return sp


# ============================================================== spin cups
CUP_COLS = [rgb("f48fb1"), rgb("7fd6b8"), rgb("b39ddb"), rgb("ffd166")]


def spin_cups(f):
    sp = Sprite(3, 3, H=190, seed=12)
    cx = cy = 1.5
    rot = f * TAU / 16
    plaza_disc(sp, cx, cy, 1.48, col=rgb("e6dccb"), border=rgb("c2b296"), rings=1)
    sp.sh_circle(cx + 0.05, cy - 0.03, 1.38, a=200)
    # turntable
    sp.cyl(cx, cy, 0, 8, 1.36, segs=48, cap=False, rot=rot,
           colfn=lambda i: rgb("7e6bc4") if i % 2 == 0 else rgb("9c8ae0"))
    sp.ring(cx, cy, 8, 1.36, rgb("fff4dc"), 1.0, segs=48)
    for k in range(8):
        a0 = rot + TAU * k / 8
        pts = [(cx, cy, 8)]
        for j in range(7):
            a = a0 + TAU / 8 * j / 6
            pts.append((cx + 1.33 * math.cos(a), cy + 1.33 * math.sin(a), 8))
        sp.poly(pts, rgb("bfeee0") if k % 2 == 0 else rgb("fff1d6"), n=(0, 0, 1))
    sp.ring(cx, cy, 8, 1.33, rgb("fffaf0"), 0.7, segs=48)
    # polka dots on rim
    for k in range(24):
        a = rot + TAU * (k + 0.5) / 24
        if math.cos(a) + math.sin(a) < 0.1:
            continue
        c = sp.P(cx + 1.37 * math.cos(a), cy + 1.37 * math.sin(a), 4)
        sp.ell(c[0], c[1], 1.1 * S, 1.0 * S, rgb("fff4dc"))
    items = [(cx + cy, "pot", None)]
    for i in range(4):
        a = rot + TAU * i / 4 + TAU / 8
        ux, uy = cx + 0.82 * math.cos(a), cy + 0.82 * math.sin(a)
        items.append((ux + uy, "cup", (ux, uy, i)))
    items.sort(key=lambda t: t[0])
    for _, kind, data in items:
        if kind == "pot":
            draw_teapot(sp, cx, cy, f)
        else:
            ux, uy, i = data
            draw_cup(sp, ux, uy, CUP_COLS[i], spin=(f * TAU / 4) * (1 if i % 2 else -1) + i, seed=i * 7 + 1)
    return sp


def draw_cup(sp, x, y, col, spin, seed):
    z0, z1 = 8, 25
    sp.disc(x, y, z0 + 0.5, 0.24, darken(col, 0.35))
    ring = [(x + 0.31 * math.cos(TAU * i / 24), y + 0.31 * math.sin(TAU * i / 24), z1) for i in range(24)]
    sp.poly(ring, darken(col, 0.42), n=(0, 0, 1), flat=True)
    # wheel in middle
    c = sp.P(x, y, z1 - 2)
    sp.ell(c[0], c[1], 3 * S, 1.6 * S, rgb("e0e0e0"))
    sp.ell(c[0], c[1] - 0.6 * S, 1.2 * S, 0.7 * S, rgb("888888"))
    # two riders
    for k, side in enumerate((-1, 1)):
        a = spin + side * 1.2 + PI
        p = sp.P(x + 0.16 * math.cos(a), y + 0.16 * math.sin(a), z1 - 1)
        props.person_head(sp, p[0], p[1], 0.9, seed=seed + k, arms_up=(k == 0 and int(spin * 10) % 2 == 0))
    sp.cyl(x, y, z0, z1 - 4, 0.22, 0.29, color=col, segs=24, cap=False)
    sp.cyl(x, y, z1 - 4, z1, 0.29, 0.31, color=rgb("fffaf0"), segs=24, cap=False)
    sp.ring(x, y, z1, 0.31, lighten(col, 0.5), 0.7, segs=24, front_only=True)
    # polka dots
    for k in range(6):
        a = spin + TAU * k / 6
        if math.cos(a) + math.sin(a) < 0.25:
            continue
        p = sp.P(x + 0.27 * math.cos(a), y + 0.27 * math.sin(a), z0 + 7)
        sp.ell(p[0], p[1], 1.3 * S, 1.2 * S, lighten(col, 0.55))
    # handle
    a = spin
    if math.cos(a) + math.sin(a) > -0.6:
        p = sp.P(x + 0.36 * math.cos(a), y + 0.36 * math.sin(a), z0 + 10)
        sp.D().ellipse([p[0] - 2.2 * S, p[1] - 3.2 * S, p[0] + 2.2 * S, p[1] + 3.2 * S],
                           outline=shade(col, 0.8) + (255,), width=int(1.4 * S))


def draw_teapot(sp, cx, cy, f):
    body = rgb("8fc9f0")
    c = sp.P(cx, cy, 30)
    # spout and handle
    sp.poly2([(c[0] + 8 * S, c[1] + 4 * S), (c[0] + 21 * S, c[1] - 9 * S), (c[0] + 23 * S, c[1] - 7 * S),
              (c[0] + 12 * S, c[1] + 8 * S)], shade(body, 0.85))
    sp.D().ellipse([c[0] - 22 * S, c[1] - 10 * S, c[0] - 8 * S, c[1] + 8 * S], outline=shade(body, 0.7) + (255,),
                   width=int(3 * S))
    sp.cyl(cx, cy, 8, 13, 0.38, 0.3, color=rgb("6fb0dc"), segs=24, cap=False)
    sp.ball2(c[0], c[1], 15, body)
    for dx, dy in ((-7, -5), (6, -8), (0, 4), (9, 3), (-9, 5), (-1, -11)):
        sp.ell(c[0] + dx * S, c[1] + dy * S, 1.8 * S, 1.5 * S, rgb("ffffff"), alpha=220)
    sp.ell(c[0], c[1] - 13 * S, 8 * S, 3 * S, shade(body, 0.8))
    sp.ell(c[0], c[1] - 14 * S, 6.5 * S, 2.2 * S, lighten(body, 0.2))
    sp.ball2(c[0], c[1] - 17 * S, 2.6, rgb("ffd166"))


# ============================================================== sky wheel
def sky_wheel(f):
    sp = Sprite(4, 4, H=330, seed=13)
    C = (2.0, 2.0)
    e = (1 / math.sqrt(2), -1 / math.sqrt(2))      # screen-horizontal axis
    nrm = (1 / math.sqrt(2), 1 / math.sqrt(2))     # towards viewer
    R = 100.0
    Rt = R / 45.255
    hub_z = R + 26
    ncab = 12
    rot = f * (TAU / ncab) / 4

    def W(t, off=0.0, r=1.0):
        return (C[0] + e[0] * Rt * r * math.cos(t) + nrm[0] * off,
                C[1] + e[1] * Rt * r * math.cos(t) + nrm[1] * off,
                hub_z + R * r * math.sin(t))

    plaza_diamond(sp, inset=0.12, grid=0.5)
    # shadows: legs + wheel disc
    sp.sh_prism([(1.2, 1.2), (2.8, 1.2), (2.8, 2.8), (1.2, 2.8)], 10, a=170)
    for s_ in (-1, 1):
        sp.sh_line((C[0] + e[0] * 1.15 * s_, C[1] + e[1] * 1.15 * s_, 0), (C[0], C[1], hub_z), 5, a=200)
    for i in range(24):
        t0, t1 = TAU * i / 24, TAU * (i + 1) / 24
        sp.sh_line(W(t0), W(t1), 3, a=170)
    # station deck
    sp.box(1.25, 1.25, 2.75, 2.75, 0, 7, rgb("d6c7a6"), top=rgb("efe3c8"))
    for k in range(1, 6):
        sp.line((1.25 + k * 0.25, 1.25, 7), (1.25 + k * 0.25, 2.75, 7), rgb("d5c6a5"), 0.5)
    legcol = rgb("e7e9f0")
    legdark = rgb("a9b0c4")

    def legs(off, lit):
        for s_ in (-1, 1):
            base = (C[0] + e[0] * 1.2 * s_ + nrm[0] * off * 1.9, C[1] + e[1] * 1.2 * s_ + nrm[1] * off * 1.9, 0)
            top = (C[0] + nrm[0] * off * 0.5, C[1] + nrm[1] * off * 0.5, hub_z)
            col = legcol if (s_ < 0) == lit else legdark
            sp.beam(base, top, 6, 3.5, shade(col, 0.95 if lit else 0.75))
        a = (C[0] + e[0] * 0.62 + nrm[0] * off * 1.2, C[1] + e[1] * 0.62 + nrm[1] * off * 1.2, 60)
        b = (C[0] - e[0] * 0.62 + nrm[0] * off * 1.2, C[1] - e[1] * 0.62 + nrm[1] * off * 1.2, 60)
        sp.beam(a, b, 2.5, 2.5, shade(legdark, 0.9))

    legs(-0.22, False)
    # back rim and spokes
    rimc = rgb("f4f5fa")
    pts_b = [W(TAU * i / 72, -0.1) for i in range(73)]
    sp.lines(pts_b, shade(rimc, 0.7), 2.2)
    pts_bi = [W(TAU * i / 72, -0.1, 0.62) for i in range(73)]
    sp.lines(pts_bi, shade(rimc, 0.7), 1.2)
    for i in range(ncab * 2):
        t = rot + TAU * i / (ncab * 2)
        sp.line(W(t, -0.1, 0.1), W(t, -0.1), shade(rimc, 0.65), 0.7)
    # gondolas
    for i in range(ncab):
        t = rot + TAU * i / ncab
        piv = sp.P(*W(t, 0.0))
        gondola(sp, piv[0], piv[1], RAINBOW[i % len(RAINBOW)], seed=i)
    # front rim, spokes, zigzag
    pts_f = [W(TAU * i / 72, 0.1) for i in range(73)]
    for i in range(ncab * 2):
        t = rot + TAU * i / (ncab * 2)
        sp.line(W(t, 0.1, 0.1), W(t, 0.1), rgb("dfe3ee"), 0.8)
    zig = []
    for i in range(ncab * 2 + 1):
        t = rot + TAU * i / (ncab * 2)
        zig.append(W(t, 0.1, 1.0 if i % 2 == 0 else 0.62))
    sp.lines(zig, rgb("dfe3ee"), 0.8)
    sp.lines([W(TAU * i / 72, 0.1, 0.62) for i in range(73)], rimc, 1.2)
    sp.lines(pts_f, rimc, 2.6)
    sp.lines([W(TAU * i / 72, 0.1, 1.0) for i in range(0, 37)], lighten(rimc, 0.5), 0.8)
    # lights
    for i in range(36):
        t = TAU * i / 36
        on = (i + f) % 3 != 0
        p = W(t, 0.12)
        c = sp.P(*p)
        col = [rgb("fff3b0"), rgb("ffb3d9"), rgb("b3e5ff")][i % 3]
        sp.ell(c[0], c[1], 1.0 * S, 1.0 * S, col if on else darken(col, 0.3))
        if on and i % 2 == 0:
            sp.glow(*p, 3.5, col, alpha=120)
    # hub
    h = sp.P(*W(0, 0.18, 0))
    sp.ell(h[0], h[1], 8 * S, 8 * S, rgb("c4cad8"))
    sp.ell(h[0] - 0.8 * S, h[1] - 0.8 * S, 6 * S, 6 * S, rgb("eef0f6"))
    sp.ell(h[0], h[1], 3 * S, 3 * S, GOLD)
    legs(0.22, True)
    # ticket booth by the entrance (2,4)
    booth(sp, 2.25, 3.35, rgb("4fa7e8"))
    return sp


def gondola(sp, px, py, col, seed=0):
    s = S
    sp.line2([(px, py), (px, py + 4 * s)], rgb("6a7088"), 0.8)
    top = py + 4 * s
    w, h = 6.0, 10.0
    sp.D().rounded_rectangle([px - w * s, top, px + w * s, top + h * s], radius=2.6 * s, fill=shade(col, 0.8) + (255,))
    sp.D().rounded_rectangle([px - w * s, top, px + (w - 1.6) * s, top + (h - 1.2) * s], radius=2.6 * s,
                             fill=col + (255,))
    sp.D().rectangle([px - (w - 1.5) * s, top + 2.2 * s, px + (w - 1.5) * s, top + 5.6 * s],
                     fill=rgb("dff3ff") + (255,))
    rng = random.Random(seed)
    if rng.random() < 0.7:
        sk = rng.choice([rgb("f1c7a0"), rgb("d9a27a"), rgb("a86e4a")])
        sp.ell(px - 2 * s, top + 4.2 * s, 1.4 * s, 1.4 * s, sk)
        if rng.random() < 0.6:
            sp.ell(px + 2.2 * s, top + 4.4 * s, 1.3 * s, 1.3 * s, rng.choice([rgb("f1c7a0"), rgb("ffd9b8")]))
    sp.D().pieslice([px - (w + 0.6) * s, top - 2.6 * s, px + (w + 0.6) * s, top + 2.4 * s], 180, 360,
                    fill=darken(col, 0.25) + (255,))


def booth(sp, x, y, col, w=0.32):
    sp.sh_prism([(x - w, y - w), (x + w, y - w), (x + w, y + w), (x - w, y + w)], 34, a=200)
    sp.box(x - w, y - w, x + w, y + w, 0, 24, rgb("f4ead4"), top=rgb("f4ead4"))
    # window on +y face
    sp.poly([(x - w * 0.6, y + w + 0.001, 10), (x + w * 0.6, y + w + 0.001, 10), (x + w * 0.6, y + w + 0.001, 20),
             (x - w * 0.6, y + w + 0.001, 20)], rgb("3a4a6a"), n=(0, 1, 0))
    sp.poly([(x - w * 0.7, y + w + 0.001, 9), (x + w * 0.7, y + w + 0.001, 9), (x + w * 0.7, y + w + 0.08, 10),
             (x - w * 0.7, y + w + 0.08, 10)], WOOD, n=(0, 0, 1))
    sp.pyramid(x - w - 0.06, y - w - 0.06, x + w + 0.06, y + w + 0.06, 24, 38, col)
    sp.ball(x, y, 39, 2, GOLD)


# ============================================================== drop tower
def drop_tower(f):
    sp = Sprite(2, 2, H=360, seed=14)
    cx = cy = 1.0
    top_z = 268
    plaza_diamond(sp, inset=0.08, grid=0.5)
    sp.sh_circle(cx + 0.05, cy - 0.03, 0.85, a=200)
    sp.sh_line((cx, cy, 0), (cx, cy, top_z), 10, a=170)
    # base plinth with hazard stripes
    sp.cyl(cx, cy, 0, 6, 0.86, color=rgb("6c6f80"), segs=32, cap_color=rgb("8c90a2"))
    sp.cyl(cx, cy, 6, 10, 0.8, segs=32, colfn=lambda i: rgb("f5c542") if i % 2 == 0 else rgb("2e2e38"),
           cap_color=rgb("b4b8c8"))
    zc = [14, 118, 236, 72][f]

    def column(z0, z1):
        z = z0
        band = 26
        while z < z1:
            zt = min(z1, (z // band + 1) * band)
            k = int(z // band)
            col = RED if k % 2 else rgb("f4f4f8")
            sp.box(cx - 0.17, cy - 0.17, cx + 0.17, cy + 0.17, z, zt, col, rim=False)
            z = zt
        sp.line((cx - 0.17, cy + 0.17, z0), (cx - 0.17, cy + 0.17, z1), rgb("ffffff"), 0.5, alpha=160)

    car_h = 13
    column(10, zc)
    # car ring with seats
    sp.cyl(cx, cy, zc, zc + car_h, 0.6, 0.56, segs=32, color=rgb("f08a24"),
           colfn=lambda i: rgb("f08a24") if i % 4 else rgb("ffc34d"), cap_color=rgb("fbd38a"))
    column(zc + car_h, top_z)
    # seat backs & riders on the front half
    for i in range(14):
        a = TAU * (i + 0.5) / 14
        if math.cos(a) + math.sin(a) < -0.1:
            continue
        p = sp.P(cx + 0.6 * math.cos(a), cy + 0.6 * math.sin(a), zc + 2)
        legs_len = 6 if f != 3 else 4
        sp.line2([(p[0] - 0.8 * S, p[1]), (p[0] - 0.8 * S, p[1] + legs_len * S)], rgb("3a4a7a"), 0.9)
        sp.line2([(p[0] + 0.8 * S, p[1]), (p[0] + 0.8 * S, p[1] + legs_len * S)], rgb("3a4a7a"), 0.9)
        q = sp.P(cx + 0.5 * math.cos(a), cy + 0.5 * math.sin(a), zc + car_h + 3)
        props.person_head(sp, q[0], q[1], 0.85, seed=i * 3 + 5, arms_up=(f == 3 and i % 2 == 0))
    # top crown
    sp.box(cx - 0.3, cy - 0.3, cx + 0.3, cy + 0.3, top_z, top_z + 12, rgb("3a4a7a"), top=rgb("51639a"))
    sp.box(cx - 0.33, cy - 0.33, cx + 0.33, cy + 0.33, top_z + 12, top_z + 15, GOLD)
    sp.line((cx, cy, top_z + 15), (cx, cy, top_z + 40), rgb("c8cbd6"), 1.0)
    on = f % 2 == 0
    lc = rgb("ff4040") if on else rgb("902020")
    sp.ball(cx, cy, top_z + 41, 2.2, lc)
    if on:
        sp.glow(cx, cy, top_z + 41, 7, rgb("ff5050"), alpha=200)
    # speed lines when dropping
    if f == 3:
        for k in range(-3, 4):
            a = sp.P(cx + 0.1 * k, cy - 0.1 * k, zc + car_h + 12)
            sp.line2([(a[0], a[1]), (a[0], a[1] - 24 * S)], rgb("ffffff"), 0.8, layer="fx", alpha=140)
    # entry booth
    booth(sp, 1.45, 1.72, rgb("e2483d"), w=0.16)
    return sp


# ============================================================== log splash
JUNGLE_GROUND = rgb("6f9a48")


def flume_items(sp, curve, hw=0.2, wall=7, base=6, lift=None):
    items = []
    n = len(curve)
    wood = rgb("a8743f")
    water = rgb("4aa8e0")
    for i in range(n):
        p, q = curve[i], curve[(i + 1) % n]
        dx, dy = q[0] - p[0], q[1] - p[1]
        l = math.hypot(dx, dy) or 1
        nx, ny = -dy / l, dx / l
        steep = (q[2] - p[2]) / ZS / max(l, 1e-3)

        def seg(p=p, q=q, nx=nx, ny=ny, i=i, steep=steep):
            A0 = (p[0] + nx * hw, p[1] + ny * hw)
            B0 = (p[0] - nx * hw, p[1] - ny * hw)
            A1 = (q[0] + nx * hw, q[1] + ny * hw)
            B1 = (q[0] - nx * hw, q[1] - ny * hw)
            zb0, zb1 = p[2] - base, q[2] - base
            zt0, zt1 = p[2] + wall, q[2] + wall
            for (S0, S1, sn) in ((A0, A1, (nx, ny, 0)), (B0, B1, (-nx, -ny, 0))):
                if dot(norm(sn), VIEW) > 0:
                    sp.poly([(S0[0], S0[1], zb0), (S1[0], S1[1], zb1), (S1[0], S1[1], zt1), (S0[0], S0[1], zt0)],
                            wood, n=sn)
            sp.poly([(A0[0], A0[1], zt0), (A1[0], A1[1], zt1), (B1[0], B1[1], zt1), (B0[0], B0[1], zt0)],
                    lighten(wood, 0.15))
            k = 0.62
            wa = [(p[0] + nx * hw * k, p[1] + ny * hw * k, zt0 - 1.5), (q[0] + nx * hw * k, q[1] + ny * hw * k, zt1 - 1.5),
                  (q[0] - nx * hw * k, q[1] - ny * hw * k, zt1 - 1.5), (p[0] - nx * hw * k, p[1] - ny * hw * k, zt0 - 1.5)]
            sp.poly(wa, water if steep > -0.4 else lighten(water, 0.25), n=(0, 0, 1), flat=True)
            if steep < -0.4 or i % 3 == 0:
                sp.line((p[0], p[1], zt0 - 1.2), (q[0], q[1], zt1 - 1.2), rgb("d8f2ff"), 0.6, alpha=200)
            if lift and lift(p) and i % 2 == 0:
                sp.line((p[0], p[1], zt0 - 1), (q[0], q[1], zt1 - 1), rgb("4a4a52"), 1.0)

        def sup(p=p, nx=nx, ny=ny):
            zb = p[2] - base
            if zb < 4:
                return
            for s_ in (1, -1):
                x, y = p[0] + nx * hw * 0.8 * s_, p[1] + ny * hw * 0.8 * s_
                sp.line((x, y, 0), (x, y, zb), WOOD_D, 1.4)
                sp.sh_line((x, y, 0), (x, y, zb), 2, a=150)
            sp.line((p[0] + nx * hw * 0.8, p[1] + ny * hw * 0.8, zb * 0.5),
                    (p[0] - nx * hw * 0.8, p[1] - ny * hw * 0.8, zb * 0.5), WOOD_D, 1.0)

        d = (p[0] + p[1] + q[0] + q[1]) / 2
        if i % 3 == 0:
            items.append((d - 0.05, sup))
        items.append((d, seg))
        sp.sh_line((p[0], p[1], p[2]), (q[0], q[1], q[2]), 10, a=140)
    return items


def log_boat(sp, curve, idx, splash=False, seed=0):
    n = len(curve)
    p = curve[idx % n]
    q = curve[(idx + 2) % n]
    a = sp.P(p[0], p[1], p[2] + 6)
    b = sp.P(q[0], q[1], q[2] + 6)
    dx, dy = b[0] - a[0], b[1] - a[1]
    l = math.hypot(dx, dy) or 1
    ux, uy = dx / l, dy / l
    vx, vy = -uy, ux
    cx, cy = a
    L, Wd = 13 * S, 5.0 * S
    pts = []
    for k in range(24):
        t = TAU * k / 24
        ex = math.cos(t) * L
        ey = math.sin(t) * Wd
        pts.append((cx + ux * ex + vx * ey, cy + uy * ex + vy * ey))
    bark = rgb("7a4e2c")
    sp.poly2([(x, y + 3 * S) for x, y in pts], darken(bark, 0.2))
    sp.poly2(pts, bark)
    inner = [(cx + (x - cx) * 0.72, cy + (y - cy) * 0.6 - 0.6 * S) for x, y in pts]
    sp.poly2(inner, rgb("4a2e1a"))
    for k, off in enumerate((-0.4, 0.3)):
        hx, hy = cx + ux * off * L, cy + uy * off * L
        props.person_head(sp, hx, hy, 0.9, seed=seed + k, arms_up=splash)
    # log end ring
    fx, fy = cx + ux * L * 0.95, cy + uy * L * 0.95
    sp.ell(fx, fy, 2.2 * S, 3.2 * S, rgb("d9a86a"))
    sp.ell(fx, fy, 1.1 * S, 1.6 * S, rgb("b07a44"))


def splash_fx(sp, x, y, z, big=True):
    c = sp.P(x, y, z)
    rng = random.Random(4)
    n = 16 if big else 6
    for k in range(n):
        ang = -PI / 2 + rng.uniform(-1.3, 1.3)
        r = rng.uniform(6, 22 if big else 9)
        px, py = c[0] + math.cos(ang) * r * S, c[1] + math.sin(ang) * r * 0.9 * S
        rr = rng.uniform(1.8, 4.2 if big else 2.4)
        sp.ell(px, py, rr * S, rr * S, rgb("ffffff"), layer="fx", alpha=225)
        sp.ell(px + 0.6 * S, py + 0.6 * S, rr * 0.7 * S, rr * 0.7 * S, rgb("bfe6ff"), layer="fx", alpha=200)


def log_splash(f):
    sp = Sprite(6, 4, H=260, seed=15)
    # jungle ground
    plaza_diamond(sp, inset=0.04, col=rgb("7aa64e"), border=rgb("5d8a3c"), grid=0)
    sp.use("ground")
    rng = random.Random(3)
    for _ in range(40):
        x, y = rng.uniform(0.3, 5.7), rng.uniform(0.3, 3.7)
        c = sp.P(x, y, 0)
        sp.ell(c[0], c[1], rng.uniform(4, 10) * S, rng.uniform(2, 5) * S,
               rng.choice([rgb("6a9644"), rgb("86b257"), rgb("8a7a4a")]), alpha=150)
    # splash pool (front right)
    pool = [(4.55, 2.55), (5.85, 2.45), (5.9, 3.85), (4.6, 3.9)]
    sp.poly([(x, y, 0) for x, y in pool], rgb("8a6a4a"), flat=True)
    sp.poly([(x + (0.08 if x < 5 else -0.08), y + (0.08 if y < 3 else -0.08), 0) for x, y in pool], rgb("3d8fc8"),
            flat=True)
    for k in range(5):
        c = sp.P(4.8 + k * 0.22, 3.0 + (k % 2) * 0.4, 0)
        sp.ell(c[0], c[1], 5 * S, 1.2 * S, rgb("a7dcff"), alpha=170)
    sp.use("obj")
    ctrl = [
        (3.9, 3.35, 12), (2.9, 3.35, 12), (1.9, 3.35, 12),
        (1.0, 3.25, 14), (0.62, 2.6, 24),
        (0.6, 1.8, 50), (0.66, 1.0, 74),
        (1.2, 0.6, 78), (2.4, 0.6, 76), (3.6, 0.6, 74), (4.6, 0.62, 72),
        (5.3, 0.9, 68),
        (5.42, 1.55, 52), (5.42, 2.3, 16), (5.3, 2.95, 7),
        (4.8, 3.35, 9),
    ]
    raw = catmull_closed(ctrl, 10)
    raw = [(x, y, max(7.0, z)) for x, y, z in raw]
    curve = resample_closed(raw, 0.12)
    items = flume_items(sp, curve, lift=lambda p: p[0] < 0.75 and 1.0 < p[1] < 2.9)
    # scenery
    for x, y, sc, sd in ((2.0, 1.7, 0.95, 1), (3.7, 2.15, 1.05, 2), (4.55, 1.45, 0.85, 3), (1.3, 1.3, 0.7, 4)):
        items.append((x + y, lambda x=x, y=y, sc=sc, sd=sd: props.palm(sp, x, y, sc, seed=sd)))
    for x, y, sd in ((1.5, 2.45, 5), (3.0, 1.45, 6), (4.35, 2.6, 7), (2.6, 2.6, 8), (5.75, 2.2, 9)):
        items.append((x + y, lambda x=x, y=y, sd=sd: props.fern(sp, x, y, 0.9, seed=sd)))
    for x, y, sd in ((2.75, 2.05, 1), (5.75, 3.75, 2), (4.65, 3.85, 3)):
        items.append((x + y, lambda x=x, y=y, sd=sd: props.jungle_rock(sp, x, y, 0.7, seed=sd)))
    for x in (1.9, 3.1):
        items.append((x + 3.82, lambda x=x: props.tiki_torch(sp, x, 3.82, 0.8, frame=f)))
    # station hut (front corner depth so it draws over the flume beneath it)
    items.append((2.45 + 3.85 + 0.1, lambda: hut(sp, 1.15, 2.95, 2.45, 3.8)))
    items.append((0.35 + 3.75, lambda: totem(sp, 0.35, 3.7, f)))
    # boat positions
    n = len(curve)

    def nearest(pt):
        return min(range(n), key=lambda i: (curve[i][0] - pt[0]) ** 2 + (curve[i][1] - pt[1]) ** 2 +
                   ((curve[i][2] - pt[2]) / 40) ** 2)

    targets = [(3.3, 3.35, 12), (0.62, 1.8, 50), (4.3, 0.62, 72), (5.38, 2.55, 10)]
    bi = nearest(targets[f])
    bp = curve[bi]
    items.append((bp[0] + bp[1] + 0.12, lambda: log_boat(sp, curve, bi, splash=(f == 3), seed=40)))
    items.sort(key=lambda t: t[0])
    for _, fn in items:
        fn()
    if f == 3:
        splash_fx(sp, 5.3, 2.95, 12, big=True)
    else:
        splash_fx(sp, 5.3, 3.05, 8, big=False)
    return sp


def hut(sp, x0, y0, x1, y1):
    bamboo = rgb("d4b26a")
    for x, y in ((x0, y0), (x1, y0), (x0, y1), (x1, y1)):
        sp.line((x, y, 0), (x, y, 34), bamboo, 1.8)
        sp.line((x, y, 0), (x, y, 34), darken(bamboo, 0.25), 0.6)
    sp.sh_prism([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], 40, a=140)
    thatch = rgb("c9a24e")
    sp.pyramid(x0 - 0.15, y0 - 0.15, x1 + 0.15, y1 + 0.15, 30, 58, thatch)
    # thatch fringe
    for k in range(18):
        t = k / 17
        a = sp.P(x0 - 0.15 + (x1 - x0 + 0.3) * t, y1 + 0.15, 30)
        sp.line2([(a[0], a[1]), (a[0] + 0.5 * S, a[1] + 3.5 * S)], darken(thatch, 0.25), 0.8)
        b = sp.P(x1 + 0.15, y0 - 0.15 + (y1 - y0 + 0.3) * t, 30)
        sp.line2([(b[0], b[1]), (b[0] - 0.5 * S, b[1] + 3.5 * S)], darken(thatch, 0.35), 0.8)


def totem(sp, x, y, f):
    cols = [rgb("c0603a"), rgb("2f8a7a"), rgb("e0a03a")]
    z = 0
    sp.sh_circle(x, y, 0.14, a=170, height=54)
    for k, c in enumerate(cols):
        sp.box(x - 0.12, y - 0.12, x + 0.12, y + 0.12, z, z + 16, c, rim=False)
        e = sp.P(x, y + 0.12, z + 10)
        sp.ell(e[0] - 3 * S, e[1] - 2 * S, 1.6 * S, 1.2 * S, rgb("ffffff"))
        sp.ell(e[0] + 2 * S, e[1] - 1 * S, 1.6 * S, 1.2 * S, rgb("ffffff"))
        sp.ell(e[0] - 3 * S, e[1] - 2 * S, 0.7 * S, 0.7 * S, rgb("1a1a1a"))
        sp.ell(e[0] + 2 * S, e[1] - 1 * S, 0.7 * S, 0.7 * S, rgb("1a1a1a"))
        sp.line2([(e[0] - 3 * S, e[1] + 3 * S), (e[0] + 2 * S, e[1] + 4 * S)], rgb("2a1a10"), 1.0)
        z += 16
    # wings
    t = sp.P(x, y, z - 6)
    sp.poly2([(t[0] - 3 * S, t[1]), (t[0] - 12 * S, t[1] - 4 * S), (t[0] - 4 * S, t[1] + 4 * S)], rgb("e0603a"))
    sp.poly2([(t[0] + 3 * S, t[1] + 2 * S), (t[0] + 12 * S, t[1] - 1 * S), (t[0] + 4 * S, t[1] + 6 * S)],
             darken(rgb("e0603a"), 0.2))


# ============================================================== timber twister
def timber_twister(f):
    sp = Sprite(8, 6, H=420, seed=16)
    plaza_diamond(sp, inset=0.05, col=rgb("8cb862"), border=rgb("74a050"), grid=0)
    sp.use("ground")
    rng = random.Random(9)
    for _ in range(50):
        x, y = rng.uniform(0.3, 7.7), rng.uniform(0.3, 5.7)
        c = sp.P(x, y, 0)
        sp.ell(c[0], c[1], rng.uniform(4, 12) * S, rng.uniform(2, 6) * S,
               rng.choice([rgb("80ac58"), rgb("98c46c"), rgb("b4a070")]), alpha=120)
    sp.use("obj")
    ctrl = [
        (5.0, 5.3, 10), (3.8, 5.3, 10), (2.6, 5.3, 10),
        (1.4, 5.1, 14), (0.8, 4.4, 28),
        (0.75, 3.3, 72), (0.75, 2.2, 116), (0.85, 1.2, 150),
        (1.5, 0.7, 156), (2.4, 0.75, 112),
        (3.3, 0.8, 32), (4.2, 0.85, 18),
        (5.2, 0.9, 62), (6.1, 0.95, 92),
        (7.0, 1.3, 96), (7.3, 2.2, 74),
        (7.2, 3.1, 28), (6.5, 3.6, 36),
        (5.5, 3.2, 70), (4.5, 2.6, 82), (3.5, 2.7, 62),
        (3.0, 3.5, 36), (3.7, 4.2, 22),
        (5.0, 4.35, 42), (6.3, 4.4, 28),
        (7.1, 4.7, 18), (7.2, 5.2, 12), (6.3, 5.35, 10),
    ]
    raw = catmull_closed(ctrl, 10)
    raw = [(x, y, max(10.0, z)) for x, y, z in raw]
    curve = resample_closed(raw, 0.11)
    n = len(curve)
    hw = 0.15
    deck = rgb("6e4a30")
    post = rgb("dcb27a")
    brace = rgb("b88a56")
    rail = rgb("d8dce6")
    items = []
    sides = []
    for i in range(n):
        p, q = curve[i - 1], curve[(i + 1) % n]
        dx, dy = q[0] - p[0], q[1] - p[1]
        l = math.hypot(dx, dy) or 1
        sides.append((-dy / l, dx / l))
    for i in range(n):
        p, q = curve[i], curve[(i + 1) % n]
        s0, s1 = sides[i], sides[(i + 1) % n]

        def seg(p=p, q=q, s0=s0, s1=s1, i=i):
            L0 = (p[0] + s0[0] * hw, p[1] + s0[1] * hw, p[2])
            R0 = (p[0] - s0[0] * hw, p[1] - s0[1] * hw, p[2])
            L1 = (q[0] + s1[0] * hw, q[1] + s1[1] * hw, q[2])
            R1 = (q[0] - s1[0] * hw, q[1] - s1[1] * hw, q[2])
            sp.poly([L0, L1, R1, R0], deck)
            sp.poly([(L0[0], L0[1], L0[2] - 3), (L1[0], L1[1], L1[2] - 3), L1, L0], darken(deck, 0.1))
            sp.line(L0, R0, darken(deck, 0.35), 0.7)
            lift = p[0] < 1.0 and p[2] > 20 and q[2] > p[2]
            if lift:
                sp.line((p[0], p[1], p[2] + 0.8), (q[0], q[1], q[2] + 0.8), rgb("3a3a40"), 1.0)
            for A, B in ((L0, L1), (R0, R1)):
                sp.line((A[0], A[1], A[2] + 1.5), (B[0], B[1], B[2] + 1.5), rail, 0.9)

        def bent(p=p, s=s0, i=i):
            zt = p[2] - 3
            if zt < 6:
                return
            ws = hw * 1.25
            Lp = (p[0] + s[0] * ws, p[1] + s[1] * ws)
            Rp = (p[0] - s[0] * ws, p[1] - s[1] * ws)
            sp.line((Lp[0], Lp[1], 0), (Lp[0], Lp[1], zt), post, 0.9)
            sp.line((Rp[0], Rp[1], 0), (Rp[0], Rp[1], zt), shade(post, 0.85), 0.9)
            sp.sh_line((p[0], p[1], 0), (p[0], p[1], zt), 2, a=110)
            z = 18
            while z < zt - 4:
                sp.line((Lp[0], Lp[1], z), (Rp[0], Rp[1], z), brace, 0.6)
                z += 22
            # cross bracing towards the next bent
            j = (i + 3) % n
            pj = curve[j]
            sj = sides[j]
            ztj = pj[2] - 3
            if ztj >= 6:
                Lj = (pj[0] + sj[0] * ws, pj[1] + sj[1] * ws)
                Rj = (pj[0] - sj[0] * ws, pj[1] - sj[1] * ws)
                top = min(zt, ztj)
                z = 0
                k = 0
                while z + 22 <= top:
                    for A, B in ((Lp, Lj), (Rp, Rj)):
                        if k % 2 == 0:
                            sp.line((A[0], A[1], z), (B[0], B[1], z + 22), brace, 0.55)
                        else:
                            sp.line((A[0], A[1], z + 22), (B[0], B[1], z), brace, 0.55)
                    z += 22
                    k += 1
            c = sp.P(Lp[0], Lp[1], 0)
            sp.ell(c[0], c[1], 1.4 * S, 0.7 * S, rgb("b0aaa0"))
            c = sp.P(Rp[0], Rp[1], 0)
            sp.ell(c[0], c[1], 1.4 * S, 0.7 * S, rgb("b0aaa0"))

        d = (p[0] + p[1] + q[0] + q[1]) / 2
        if i % 3 == 0:
            items.append((p[0] + p[1] - 0.04, bent))
        items.append((d + 0.02, seg))
        sp.sh_line(p, q, 7, a=120)

    def nearest(pt):
        return min(range(n), key=lambda i: (curve[i][0] - pt[0]) ** 2 + (curve[i][1] - pt[1]) ** 2 +
                   ((curve[i][2] - pt[2]) / 40) ** 2)

    targets = [(3.4, 5.3, 10), (0.78, 2.0, 120), (3.9, 0.84, 20), (4.7, 2.62, 82)]
    head = nearest(targets[f])
    gap = max(3, int(round(0.42 / 0.11)))
    for k in range(3):
        idx = (head - k * gap) % n
        items.append((curve[idx][0] + curve[idx][1] + 0.08,
                      lambda idx=idx, k=k: coaster_car(sp, curve, idx, k, arms=(f in (2, 3)))))
    # station platform + canopy
    items.append((5.2 + 5.95, lambda: station(sp)))
    items.sort(key=lambda t: t[0])
    for _, fn in items:
        fn()
    # flags on the crest
    for x, y, z, c in ((1.5, 0.7, 156, RED), (6.6, 1.1, 96, rgb("f5d04a"))):
        sp.line((x, y, z + 2), (x, y, z + 22), rgb("8a8a96"), 0.8)
        t = sp.P(x, y, z + 22)
        w = [0, 1, 0, -1][f]
        sp.poly2([(t[0], t[1]), (t[0] + 9 * S, t[1] + (2 + w) * S), (t[0], t[1] + 5 * S)], c)
    return sp


def coaster_car(sp, curve, idx, k, arms=False):
    n = len(curve)
    p = curve[idx]
    q = curve[(idx + 1) % n]
    o = curve[(idx - 1) % n]
    t = norm((q[0] - o[0], q[1] - o[1], (q[2] - o[2]) / ZS))
    side = norm((-t[1], t[0], 0))
    up = norm((side[1] * t[2] - side[2] * t[1], side[2] * t[0] - side[0] * t[2], side[0] * t[1] - side[1] * t[0]))
    if up[2] < 0:
        up = (-up[0], -up[1], -up[2])
    col = [RED, rgb("e5533c"), rgb("d8453a")][k]
    c = (p[0] + up[0] * 6 / ZS, p[1] + up[1] * 6 / ZS, p[2] + 7)
    sp.obox(c, t, side, up, 0.17, 0.15, 4.5 / ZS, col, top=rgb("3a2a2a"))
    # riders
    for j, off in enumerate((-0.07, 0.07)):
        hp = (c[0] + t[0] * off, c[1] + t[1] * off, c[2] + 4)
        h = sp.P(*hp)
        props.person_head(sp, h[0], h[1], 0.85, seed=idx * 3 + j + k * 11, arms_up=arms)
    # yellow trim stripe
    a = (c[0] + side[0] * 0.151 - t[0] * 0.16, c[1] + side[1] * 0.151 - t[1] * 0.16, c[2])
    b = (c[0] + side[0] * 0.151 + t[0] * 0.16, c[1] + side[1] * 0.151 + t[1] * 0.16, c[2] + t[2] * 0.32 * ZS)
    if dot(side, VIEW) > 0:
        sp.line(a, b, rgb("ffd166"), 0.8)
    a = (c[0] - side[0] * 0.151 - t[0] * 0.16, c[1] - side[1] * 0.151 - t[1] * 0.16, c[2])
    b = (c[0] - side[0] * 0.151 + t[0] * 0.16, c[1] - side[1] * 0.151 + t[1] * 0.16, c[2] + t[2] * 0.32 * ZS)
    if dot((-side[0], -side[1], 0), VIEW) > 0:
        sp.line(a, b, rgb("ffd166"), 0.8)


def station(sp):
    x0, x1, y0, y1 = 2.3, 5.3, 5.5, 5.95
    sp.sh_prism([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], 44, a=150)
    sp.box(x0, y0, x1, y1, 0, 9, rgb("c9a77a"), top=rgb("e2c79a"))
    for k in range(1, 12):
        x = x0 + (x1 - x0) * k / 12
        sp.line((x, y0, 9), (x, y1, 9), rgb("c4a070"), 0.5)
    for x in (x0 + 0.1, (x0 + x1) / 2, x1 - 0.1):
        sp.line((x, y1 - 0.08, 9), (x, y1 - 0.08, 40), WOOD_D, 1.4)
    sp.gable(x0 - 0.1, y0 - 0.12, x1 + 0.1, y1 + 0.08, 38, 50, rgb("c0503c"), ridge="x", rows=3)
    # sign
    c = sp.P((x0 + x1) / 2, y1 + 0.08, 44)
    sp.D().rounded_rectangle([c[0] - 18 * S, c[1] - 4 * S, c[0] + 18 * S, c[1] + 4 * S], radius=2 * S,
                             fill=rgb("fff4dc") + (255,), outline=WOOD_D + (255,), width=S)
    for k in range(5):
        sp.line2([(c[0] - 13 * S + k * 6.5 * S, c[1] - 1.5 * S), (c[0] - 10 * S + k * 6.5 * S, c[1] + 1.5 * S)],
                 RED, 1.4)


# ============================================================== ghost manor
WALL = rgb("6e6384")
TRIM = rgb("3a3048")
ROOF = rgb("463a5a")
GLOW = rgb("b6ff8a")
AMBER = rgb("ffc46a")


def window(sp, face, a0, a1, z0, z1, state, plane):
    """face 'y' -> on plane y=plane spanning x a0..a1; face 'x' -> plane x=plane spanning y a0..a1."""
    if face == "y":
        P = lambda a, z: (a, plane + 0.002, z)
        n = (0, 1, 0)
    else:
        P = lambda a, z: (plane + 0.002, a, z)
        n = (1, 0, 0)
    am = (a0 + a1) / 2
    zt = z1 + (a1 - a0) * 18
    frame = [P(a0 - 0.04, z0 - 2), P(a1 + 0.04, z0 - 2), P(a1 + 0.04, z1), P(am, zt + 2), P(a0 - 0.04, z1)]
    sp.poly(frame, TRIM, n=n)
    col = {0: rgb("2a2238"), 1: mix(rgb("2a2238"), GLOW, 0.45), 2: GLOW, 3: AMBER}[state]
    glass = [P(a0, z0), P(a1, z0), P(a1, z1), P(am, zt), P(a0, z1)]
    sp.poly(glass, col, n=n, flat=True)
    sp.line(P(am, z0), P(am, zt), TRIM, 0.6)
    sp.line(P(a0, (z0 + z1) / 2), P(a1, (z0 + z1) / 2), TRIM, 0.6)
    if state >= 2:
        c = sp.P(*P(am, (z0 + zt) / 2))
        sp.glow2(c[0], c[1], 9, col, alpha=150)


def ghost_manor(f):
    sp = Sprite(4, 4, H=300, seed=17)
    rng = random.Random(100 + f)
    plaza_diamond(sp, inset=0.04, col=rgb("4d5a44"), border=rgb("3a4436"), grid=0)
    sp.use("ground")
    r2 = random.Random(5)
    for _ in range(30):
        x, y = r2.uniform(0.3, 3.7), r2.uniform(0.3, 3.7)
        c = sp.P(x, y, 0)
        sp.ell(c[0], c[1], r2.uniform(4, 10) * S, r2.uniform(2, 5) * S,
               r2.choice([rgb("5a6650"), rgb("44503e"), rgb("5c5068")]), alpha=150)
    # flagstone path from porch to front edge (entrance tile x 2..3)
    for k in range(6):
        y = 3.4 + k * 0.11
        c = sp.P(2.38 + (0.04 if k % 2 else -0.04), y, 0)
        sp.ell(c[0], c[1], 5 * S, 2.2 * S, rgb("8a8698"))
        sp.ell(c[0] - 0.5 * S, c[1] - 0.4 * S, 4 * S, 1.6 * S, rgb("a29eb2"))
    sp.use("obj")
    hx0, hy0, hx1, hy1 = 1.2, 0.6, 3.5, 2.9
    sp.sh_prism([(hx0, hy0), (hx1, hy0), (hx1, hy1), (hx0, hy1)], 90, a=200)
    props.dead_tree(sp, 0.55, 0.65, 1.2, seed=3)
    # house body
    sp.box(hx0, hy0, hx1, hy1, 0, 6, rgb("4a4058"), rim=False)
    sp.box(hx0 + 0.04, hy0 + 0.04, hx1 - 0.04, hy1 - 0.04, 6, 60, WALL, rim=False)
    # siding lines
    for z in range(12, 60, 6):
        sp.line((hx0 + 0.04, hy1 - 0.035, z), (hx1 - 0.04, hy1 - 0.035, z), shade(WALL, 0.7), 0.4)
        sp.line((hx1 - 0.035, hy1 - 0.04, z), (hx1 - 0.035, hy0 + 0.04, z), shade(WALL, 0.52), 0.4)
    sp.box(hx0, hy0, hx1, hy1, 30, 33, TRIM, rim=False)
    states = [rng.choice([0, 1, 2, 2, 3]) for _ in range(12)]
    yf = hy1 - 0.04
    xf = hx1 - 0.04
    window(sp, "y", 1.4, 1.75, 10, 24, states[0], yf)
    window(sp, "y", 2.95, 3.3, 10, 24, states[1], yf)
    window(sp, "y", 1.4, 1.75, 38, 52, states[2], yf)
    window(sp, "y", 2.95, 3.3, 38, 52, states[3], yf)
    window(sp, "x", 0.85, 1.2, 10, 24, states[4], xf)
    window(sp, "x", 1.75, 2.1, 10, 24, states[5], xf)
    window(sp, "x", 0.85, 1.2, 38, 52, states[6], xf)
    window(sp, "x", 1.75, 2.1, 38, 52, states[7], xf)
    window(sp, "x", 2.35, 2.6, 38, 52, states[8], xf)
    # roof (gable towards +y) with chimney between slopes
    rx0, ry0, rx1, ry1 = hx0 - 0.12, hy0 - 0.12, hx1 + 0.12, hy1 + 0.14
    xm = (rx0 + rx1) / 2
    sp.poly([(rx0, ry0, 60), (xm, ry0, 112), (xm, ry1, 112), (rx0, ry1, 60)], ROOF)
    sp.box(1.55, 0.95, 1.8, 1.2, 70, 124, rgb("5a4a5a"), top=rgb("2a2028"))
    sp.box(1.5, 0.9, 1.85, 1.25, 120, 126, rgb("6a5a6a"))
    sp.gable(rx0, ry0, rx1, ry1, 60, 112, ROOF, ridge="y", gable_color=WALL, rows=6)
    # gable trim + round attic window
    sp.lines([(rx0, ry1, 60), (xm, ry1, 112), (rx1, ry1, 60)], TRIM, 2.0)
    c = sp.P(xm, ry1 + 0.002, 80)
    st = states[9]
    wc = {0: rgb("2a2238"), 1: mix(rgb("2a2238"), GLOW, 0.45), 2: GLOW, 3: AMBER}[st]
    sp.ell(c[0], c[1], 7 * S, 7 * S, TRIM)
    sp.ell(c[0], c[1], 5 * S, 5 * S, wc)
    sp.line2([(c[0] - 5 * S, c[1]), (c[0] + 5 * S, c[1])], TRIM, 0.7)
    sp.line2([(c[0], c[1] - 5 * S), (c[0], c[1] + 5 * S)], TRIM, 0.7)
    if st >= 2:
        sp.glow2(c[0], c[1], 10, wc, alpha=150)
    # ridge spikes
    for k in range(5):
        y = ry0 + (ry1 - ry0) * (k + 0.5) / 5
        sp.line((xm, y, 112), (xm, y, 120), TRIM, 0.9)
    # porch
    px0, px1, py0, py1 = 1.75, 2.95, hy1, 3.4
    sp.box(px0, py0, px1, py1, 0, 5, rgb("5a4a4a"), top=rgb("7a6a6a"))
    door = [(2.2, hy1 - 0.035, 5), (2.56, hy1 - 0.035, 5), (2.56, hy1 - 0.035, 26), (2.38, hy1 - 0.035, 31),
            (2.2, hy1 - 0.035, 26)]
    sp.poly(door, rgb("2a1e2a"), n=(0, 1, 0))
    sp.poly([(2.25, hy1 - 0.03, 6), (2.51, hy1 - 0.03, 6), (2.51, hy1 - 0.03, 24), (2.25, hy1 - 0.03, 24)],
            mix(rgb("2a1e2a"), GLOW, [0.25, 0.4, 0.15, 0.35][f]), n=(0, 1, 0), flat=True)
    for x in (px0 + 0.06, px1 - 0.06):
        sp.line((x, py1 - 0.06, 5), (x, py1 - 0.06, 34), TRIM, 1.4)
    sp.poly([(px0 - 0.06, py0, 38), (px1 + 0.06, py0, 38), (px1 + 0.06, py1 + 0.08, 32), (px0 - 0.06, py1 + 0.08, 32)],
            ROOF)
    sp.poly([(px0 - 0.06, py1 + 0.08, 32), (px1 + 0.06, py1 + 0.08, 32), (px1 + 0.06, py1 + 0.08, 30),
             (px0 - 0.06, py1 + 0.08, 30)], TRIM, n=(0, 1, 0))
    # tower (front-left)
    tx, ty, tr = 0.78, 2.55, 0.42
    sp.sh_circle(tx, ty, tr, a=180, height=150)
    sp.cyl(tx, ty, 0, 96, tr, segs=8, rot=PI / 8, color=WALL)
    sp.cyl(tx, ty, 58, 62, tr + 0.03, segs=8, rot=PI / 8, color=TRIM)
    for k in range(8):
        a = PI / 8 + TAU * (k + 0.5) / 8
        if math.cos(a) + math.sin(a) < 0.3:
            continue
        for z0 in (14, 68):
            wx, wy = tx + tr * 0.93 * math.cos(a), ty + tr * 0.93 * math.sin(a)
            st = states[(k + z0) % 12]
            col = {0: rgb("2a2238"), 1: mix(rgb("2a2238"), GLOW, 0.45), 2: GLOW, 3: AMBER}[st]
            ux, uy = -math.sin(a) * 0.1, math.cos(a) * 0.1
            nrm = (math.cos(a), math.sin(a), 0)
            sp.poly([(wx - ux * 1.3, wy - uy * 1.3, z0 - 2), (wx + ux * 1.3, wy + uy * 1.3, z0 - 2),
                     (wx + ux * 1.3, wy + uy * 1.3, z0 + 16), (wx, wy, z0 + 21), (wx - ux * 1.3, wy - uy * 1.3, z0 + 16)],
                    TRIM, n=nrm)
            sp.poly([(wx - ux, wy - uy, z0), (wx + ux, wy + uy, z0), (wx + ux, wy + uy, z0 + 14), (wx, wy, z0 + 18),
                     (wx - ux, wy - uy, z0 + 14)], col, flat=True)
            if st >= 2:
                c = sp.P(wx, wy, z0 + 8)
                sp.glow2(c[0], c[1], 8, col, alpha=140)
    sp.cyl(tx, ty, 94, 100, tr + 0.08, tr + 0.1, segs=8, rot=PI / 8, color=TRIM)
    sp.cone(tx, ty, 100, 178, tr + 0.12, segs=8, rot=PI / 8, color=ROOF)
    sp.line((tx, ty, 176), (tx, ty, 192), TRIM, 1.0)
    sp.ball(tx, ty, 186, 1.8, rgb("8a7a9a"))
    # bats around the spire
    for k in range(3):
        a = f * PI / 2 + k * TAU / 3
        c = sp.P(tx + 0.5 * math.cos(a), ty + 0.5 * math.sin(a), 170 + 12 * math.sin(a * 2 + k))
        wing = 3 if (f + k) % 2 else 1
        sp.poly2([(c[0] - 6 * S, c[1] - wing * S), (c[0] - 2 * S, c[1] + 0.5 * S), (c[0], c[1] - 1 * S),
                  (c[0] + 2 * S, c[1] + 0.5 * S), (c[0] + 6 * S, c[1] - wing * S), (c[0], c[1] + 2 * S)],
                 rgb("1e1626"), layer="fx")
    # yard: gravestones, dead tree, fence, lanterns
    for x, y, sd in ((0.45, 3.45, 1), (0.95, 3.55, 2), (1.4, 3.5, 3)):
        props.gravestone(sp, x, y, 0.8, seed=sd)
    props.iron_fence(sp, (0.1, 3.88), (1.95, 3.88))
    props.iron_fence(sp, (2.8, 3.88), (3.88, 3.88))
    props.iron_fence(sp, (3.88, 0.12), (3.88, 3.88))
    for x in (1.95, 2.8):
        props.lantern(sp, x, 3.9, 0.75, frame=f)
    # ghost
    gpos = [(1.2, 0.9, 132), (3.75, 1.4, 82), (0.4, 3.2, 40), (2.9, 3.1, 62)][f]
    ghost(sp, *gpos, f)
    return sp


def ghost(sp, x, y, z, f):
    c = sp.P(x, y, z)
    s = S
    body = rgb("eef8ff")
    pts = []
    for k in range(13):
        a = PI + PI * k / 12
        pts.append((c[0] + math.cos(a) * 7 * s, c[1] + math.sin(a) * 8 * s))
    wave = f * 1.5
    for k in range(7):
        t = k / 6
        pts.append((c[0] + (7 - 14 * t) * s * -1 + 0, c[1] + (8 + 2.5 * math.sin(t * TAU * 1.5 + wave)) * s))
    pts = pts[:13] + [(c[0] + 7 * s, c[1] + 9 * s)] + [
        (c[0] + (7 - 14 * k / 6) * s, c[1] + (9 + 2.5 * math.sin(k + wave)) * s) for k in range(7)]
    sp.poly2(pts, body, layer="fx", alpha=200)
    sp.ell(c[0] - 2.5 * s, c[1] - 1 * s, 1.3 * s, 1.8 * s, rgb("1e1626"), layer="fx", alpha=230)
    sp.ell(c[0] + 2.5 * s, c[1] - 1 * s, 1.3 * s, 1.8 * s, rgb("1e1626"), layer="fx", alpha=230)
    sp.ell(c[0], c[1] + 3 * s, 1.4 * s, 1.0 * s, rgb("1e1626"), layer="fx", alpha=200)
    sp.glow2(c[0], c[1] + 2 * s, 14, rgb("c8ffd8"), alpha=110)


RIDES = {
    "carousel": (3, 3, carousel),
    "spin_cups": (3, 3, spin_cups),
    "sky_wheel": (4, 4, sky_wheel),
    "drop_tower": (2, 2, drop_tower),
    "log_splash": (6, 4, log_splash),
    "timber_twister": (8, 6, timber_twister),
    "ghost_manor": (4, 4, ghost_manor),
}


def build_ride(key):
    w, h, fn = RIDES[key]
    frames = [fn(f).finalize() for f in range(4)]
    return w, h, crop_top(frames)
