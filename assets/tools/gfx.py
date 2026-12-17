"""Tiny isometric software renderer used by make_art.py.

World space: x, y in tiles (x grows down-right on screen, y grows down-left),
z in screen pixels (up).  Each Sprite covers an object footprint of w x h
tiles; its image is exactly (w+h)*32 px wide and the bottom vertex of the
footprint diamond sits on the bottom edge of the image at x = w*32.

Everything is drawn at S x resolution and downsampled with LANCZOS in
`Sprite.finalize`, which also adds a soft ground shadow, a 1px silhouette
outline and a blurred glow layer.
"""
from __future__ import annotations

import math
import random

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

S = 3                      # supersampling factor
ZS = 36.0                  # screen px per tile-unit of height (for normals)
PI = math.pi
TAU = 2 * math.pi


def norm(v):
    l = math.sqrt(sum(a * a for a in v)) or 1.0
    return tuple(a / l for a in v)


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


LIGHT = norm((-0.5, 0.5, 1.0))     # from screen-left / above
VIEW = norm((1.0, 1.0, 0.82))      # towards the viewer
AMB = 0.6
SH_DIR = (0.40, -0.16)             # ground offset of a shadow per tile-unit of height


# ----------------------------------------------------------------- colours
def clamp8(v):
    return max(0, min(255, int(round(v))))


def rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def mix(a, b, t):
    return tuple(clamp8(x + (y - x) * t) for x, y in zip(a[:3], b[:3]))


def lighten(c, t):
    return mix(c, (255, 255, 255), t)


def darken(c, t):
    return mix(c, (0, 0, 0), t)


def shade(c, s):
    """Scale colour by light factor s (1 = fully lit top face).  Shadows get a
    cool tint, over-lit faces drift to white."""
    r, g, b = c[:3]
    if s >= 1.0:
        t = min(1.0, s - 1.0) * 0.6
        return (clamp8(r + (255 - r) * t), clamp8(g + (255 - g) * t), clamp8(b + (255 - b) * t))
    k = 1.0 - s
    return (clamp8(r * s - 12 * k), clamp8(g * s - 3 * k), clamp8(b * s + 24 * k))


def lightf(n):
    n = norm(n)
    if dot(n, VIEW) < 0:
        n = (-n[0], -n[1], -n[2])
    d = dot(n, LIGHT) / LIGHT[2]
    return AMB + (1 - AMB) * max(0.0, min(1.25, d))


def newell(pts):
    n = [0.0, 0.0, 0.0]
    m = len(pts)
    for i in range(m):
        x1, y1, z1 = pts[i]
        x2, y2, z2 = pts[(i + 1) % m]
        z1 /= ZS
        z2 /= ZS
        n[0] += (y1 - y2) * (z1 + z2)
        n[1] += (z1 - z2) * (x1 + x2)
        n[2] += (x1 - x2) * (y1 + y2)
    return norm(n)


def convex_hull(points):
    pts = sorted(set(points))
    if len(pts) <= 2:
        return pts

    def cr(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lower, upper = [], []
    for p in pts:
        while len(lower) >= 2 and cr(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    for p in reversed(pts):
        while len(upper) >= 2 and cr(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]


def blur_rgba(im, radius):
    """Gaussian blur with premultiplied alpha (no dark fringes)."""
    a = np.asarray(im).astype(np.float32) / 255.0
    al = a[..., 3:4]
    pre = np.concatenate([a[..., :3] * al, al], -1)
    pim = Image.fromarray((pre * 255 + 0.5).astype(np.uint8), "RGBA")
    b = np.asarray(pim.filter(ImageFilter.GaussianBlur(radius))).astype(np.float32) / 255.0
    bal = b[..., 3:4]
    col = np.where(bal > 1e-4, b[..., :3] / np.maximum(bal, 1e-4), 0.0)
    out = np.concatenate([np.clip(col, 0, 1), bal], -1)
    return Image.fromarray((out * 255 + 0.5).astype(np.uint8), "RGBA")


# ------------------------------------------------------------------ curves
def catmull_closed(ctrl, per=12):
    out = []
    n = len(ctrl)
    for i in range(n):
        p0, p1, p2, p3 = ctrl[(i - 1) % n], ctrl[i], ctrl[(i + 1) % n], ctrl[(i + 2) % n]
        for k in range(per):
            t = k / per
            out.append(tuple(
                0.5 * ((2 * b) + (-a + c) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (-a + 3 * b - 3 * c + d) * t ** 3)
                for a, b, c, d in zip(p0, p1, p2, p3)))
    return out


def resample_closed(pts, step):
    """Resample a closed polyline (x, y, zpx) to roughly uniform spacing."""
    def dist(a, b):
        return math.sqrt((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + ((a[2] - b[2]) / ZS) ** 2)

    loop = pts + [pts[0]]
    cum = [0.0]
    for i in range(1, len(loop)):
        cum.append(cum[-1] + dist(loop[i - 1], loop[i]))
    total = cum[-1]
    n = max(8, int(total / step))
    out = []
    j = 0
    for k in range(n):
        s = total * k / n
        while cum[j + 1] < s:
            j += 1
        t = (s - cum[j]) / max(1e-9, cum[j + 1] - cum[j])
        a, b = loop[j], loop[j + 1]
        out.append(tuple(a[i] + (b[i] - a[i]) * t for i in range(3)))
    return out


# ------------------------------------------------------------------ sprite
class Sprite:
    LAYERS = ("ground", "obj", "fx", "glow")

    def __init__(self, w=1, h=1, H=128, seed=0):
        self.w, self.h = w, h
        self.W = (w + h) * 32
        self.H = H
        self.ox = h * 32
        self.oy = H - (w + h) * 16
        size = (self.W * S, self.H * S)
        self.size = size
        self.layers = {n: Image.new("RGBA", size, (0, 0, 0, 0)) for n in self.LAYERS}
        self.dr = {n: ImageDraw.Draw(im, "RGBA") for n, im in self.layers.items()}
        self.shadow = Image.new("L", size, 0)
        self.sd = ImageDraw.Draw(self.shadow)
        self.has_shadow = False
        self.cur = "obj"
        self.rng = random.Random(seed)

    # projection --------------------------------------------------------
    def P(self, x, y, z=0.0):
        return ((self.ox + (x - y) * 32) * S, (self.oy + (x + y) * 16 - z) * S)

    def use(self, layer):
        self.cur = layer
        return self

    def D(self, layer=None):
        return self.dr[layer or self.cur]

    # 3D primitives -----------------------------------------------------
    def poly(self, pts, color, n=None, flat=False, alpha=255, layer=None, outline=None, ow=1.0):
        c = tuple(color[:3]) if flat else shade(color, lightf(n if n is not None else newell(pts)))
        xy = [self.P(*p) for p in pts]
        d = self.D(layer)
        d.polygon(xy, fill=c + (alpha,))
        if outline is not None:
            d.line(xy + [xy[0]], fill=tuple(outline[:3]) + (alpha,), width=max(1, int(round(ow * S))), joint="curve")
        return c

    def box(self, x0, y0, x1, y1, z0, z1, color, top=None, left=None, right=None, rim=True, layer=None):
        self.poly([(x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)], left or color, n=(0, 1, 0), layer=layer)
        self.poly([(x1, y1, z0), (x1, y0, z0), (x1, y0, z1), (x1, y1, z1)], right or color, n=(1, 0, 0), layer=layer)
        tc = top or color
        self.poly([(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], tc, n=(0, 0, 1), layer=layer)
        if rim:
            self.lines([(x0, y1, z1), (x1, y1, z1), (x1, y0, z1)], lighten(tc, 0.35), 0.6, layer=layer)

    def obox(self, c, ax, ay, az, hx, hy, hz, color, top=None, layer=None):
        """Oriented box. c=(x,y,zpx); axes are unit vectors in tile units."""
        def corner(sx, sy, sz):
            return (c[0] + ax[0] * hx * sx + ay[0] * hy * sy + az[0] * hz * sz,
                    c[1] + ax[1] * hx * sx + ay[1] * hy * sy + az[1] * hz * sz,
                    c[2] + (ax[2] * hx * sx + ay[2] * hy * sy + az[2] * hz * sz) * ZS)
        neg = lambda v: (-v[0], -v[1], -v[2])
        faces = [
            (ax, [corner(1, -1, -1), corner(1, 1, -1), corner(1, 1, 1), corner(1, -1, 1)], color),
            (neg(ax), [corner(-1, -1, -1), corner(-1, 1, -1), corner(-1, 1, 1), corner(-1, -1, 1)], color),
            (ay, [corner(-1, 1, -1), corner(1, 1, -1), corner(1, 1, 1), corner(-1, 1, 1)], color),
            (neg(ay), [corner(-1, -1, -1), corner(1, -1, -1), corner(1, -1, 1), corner(-1, -1, 1)], color),
            (az, [corner(-1, -1, 1), corner(1, -1, 1), corner(1, 1, 1), corner(-1, 1, 1)], top or color),
            (neg(az), [corner(-1, -1, -1), corner(1, -1, -1), corner(1, 1, -1), corner(-1, 1, -1)], color),
        ]
        for n, pts, col in faces:
            if dot(norm(n), VIEW) > 0.01:
                self.poly(pts, col, n=n, layer=layer)
        return corner

    def cyl(self, cx, cy, z0, z1, r0, r1=None, color=(200, 200, 200), segs=24, rot=0.0, colfn=None,
            cap=True, cap_color=None, open_top=False, inner=None, layer=None, cap_flat=False):
        r1 = r0 if r1 is None else r1
        hz = max(1e-3, (z1 - z0) / ZS)
        facets = []
        for i in range(segs):
            a0 = rot + TAU * i / segs
            a1 = rot + TAU * (i + 1) / segs
            am = (a0 + a1) / 2
            n = norm((math.cos(am) * hz, math.sin(am) * hz, r0 - r1))
            if dot(n, VIEW) <= 0.0:
                continue
            col = colfn(i) if colfn else color
            pts = [(cx + r0 * math.cos(a0), cy + r0 * math.sin(a0), z0),
                   (cx + r0 * math.cos(a1), cy + r0 * math.sin(a1), z0),
                   (cx + r1 * math.cos(a1), cy + r1 * math.sin(a1), z1),
                   (cx + r1 * math.cos(a0), cy + r1 * math.sin(a0), z1)]
            facets.append((math.cos(am) + math.sin(am), pts, col, n))
        facets.sort(key=lambda f: f[0])
        ring = [(cx + r1 * math.cos(rot + TAU * i / segs), cy + r1 * math.sin(rot + TAU * i / segs), z1) for i in range(segs)]
        if open_top:
            self.poly(ring, inner or darken(color, 0.5), n=(0, 0, 1), flat=True, layer=layer)
        for _, pts, col, n in facets:
            self.poly(pts, col, n=n, layer=layer)
        if cap and not open_top:
            self.poly(ring, cap_color or color, n=(0, 0, 1), flat=cap_flat, layer=layer)
        return ring

    def cone(self, cx, cy, z0, z1, r, color=(200, 200, 200), segs=24, rot=0.0, colfn=None, layer=None):
        hz = max(1e-3, (z1 - z0) / ZS)
        tris = []
        for i in range(segs):
            a0 = rot + TAU * i / segs
            a1 = rot + TAU * (i + 1) / segs
            am = (a0 + a1) / 2
            n = norm((math.cos(am) * hz, math.sin(am) * hz, r))
            if dot(n, VIEW) <= -0.05:
                continue
            col = colfn(i) if colfn else color
            pts = [(cx + r * math.cos(a0), cy + r * math.sin(a0), z0),
                   (cx + r * math.cos(a1), cy + r * math.sin(a1), z0),
                   (cx, cy, z1)]
            tris.append((math.cos(am) + math.sin(am), pts, col, n))
        tris.sort(key=lambda f: f[0])
        for _, pts, col, n in tris:
            self.poly(pts, col, n=n, layer=layer)

    def pyramid(self, x0, y0, x1, y1, z0, z1, color, layer=None):
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        A, B, C, Dd = (x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)
        T = (cx, cy, z1)
        for tri in ([A, B, T], [Dd, A, T], [B, C, T], [C, Dd, T]):
            self.poly(tri, color, layer=layer)

    def gable(self, x0, y0, x1, y1, z0, z1, color, ridge="y", gable_color=None, rows=0, layer=None):
        """Gabled roof. ridge='y': slopes face -x/+x, gable triangle on the +y end."""
        gc = gable_color or color
        if ridge == "y":
            xm = (x0 + x1) / 2
            back = [(x0, y0, z0), (xm, y0, z1), (xm, y1, z1), (x0, y1, z0)]
            front = [(xm, y0, z1), (x1, y0, z0), (x1, y1, z0), (xm, y1, z1)]
            tri = [(x0, y1, z0), (x1, y1, z0), (xm, y1, z1)]
            self.poly(back, color, layer=layer)
            self.poly(front, color, layer=layer)
            self.poly(tri, gc, n=(0, 1, 0), layer=layer)
            if rows:
                c = darken(shade(color, lightf(newell(front))), 0.18)
                for k in range(1, rows):
                    t = k / rows
                    xa = xm + (x1 - xm) * t
                    za = z1 + (z0 - z1) * t
                    self.line((xa, y0, za), (xa, y1, za), c, 0.6, layer=layer)
        else:
            ym = (y0 + y1) / 2
            back = [(x0, y0, z0), (x1, y0, z0), (x1, ym, z1), (x0, ym, z1)]
            front = [(x0, ym, z1), (x1, ym, z1), (x1, y1, z0), (x0, y1, z0)]
            tri = [(x1, y0, z0), (x1, y1, z0), (x1, ym, z1)]
            self.poly(back, color, layer=layer)
            self.poly(front, color, layer=layer)
            self.poly(tri, gc, n=(1, 0, 0), layer=layer)
            if rows:
                c = darken(shade(color, lightf(newell(front))), 0.18)
                for k in range(1, rows):
                    t = k / rows
                    ya = ym + (y1 - ym) * t
                    za = z1 + (z0 - z1) * t
                    self.line((x0, ya, za), (x1, ya, za), c, 0.6, layer=layer)

    def disc(self, cx, cy, z, r, color, flat=True, segs=40, alpha=255, layer=None, outline=None, ow=1.0):
        pts = [(cx + r * math.cos(TAU * i / segs), cy + r * math.sin(TAU * i / segs), z) for i in range(segs)]
        self.poly(pts, color, n=(0, 0, 1), flat=flat, alpha=alpha, layer=layer, outline=outline, ow=ow)

    def ring(self, cx, cy, z, r, color, w=1.0, segs=40, layer=None, front_only=False, alpha=255):
        pts = []
        for i in range(segs + 1):
            a = TAU * i / segs
            if front_only and math.cos(a) + math.sin(a) < -0.2:
                if len(pts) > 1:
                    self.lines(pts, color, w, layer=layer, alpha=alpha)
                pts = []
                continue
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a), z))
        if len(pts) > 1:
            self.lines(pts, color, w, layer=layer, alpha=alpha)

    def line(self, p, q, color, w=1.0, layer=None, alpha=255):
        self.D(layer).line([self.P(*p), self.P(*q)], fill=tuple(color[:3]) + (alpha,), width=max(1, int(round(w * S))))

    def lines(self, pts, color, w=1.0, layer=None, alpha=255):
        self.D(layer).line([self.P(*p) for p in pts], fill=tuple(color[:3]) + (alpha,),
                           width=max(1, int(round(w * S))), joint="curve")

    def beam(self, p, q, w0, w1, color, layer=None, alpha=255):
        """Screen-space tapered beam between two world points (w in px)."""
        a = self.P(*p)
        b = self.P(*q)
        dx, dy = b[0] - a[0], b[1] - a[1]
        l = math.hypot(dx, dy) or 1
        nx, ny = -dy / l, dx / l
        h0, h1 = w0 * S / 2, w1 * S / 2
        self.D(layer).polygon([(a[0] + nx * h0, a[1] + ny * h0), (b[0] + nx * h1, b[1] + ny * h1),
                               (b[0] - nx * h1, b[1] - ny * h1), (a[0] - nx * h0, a[1] - ny * h0)],
                              fill=tuple(color[:3]) + (alpha,))

    # 2D helpers (coordinates in S-scaled canvas px) ---------------------
    def ell(self, cx, cy, rx, ry, color, layer=None, alpha=255, outline=None, ow=1.0):
        self.D(layer).ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=tuple(color[:3]) + (alpha,),
                              outline=None if outline is None else tuple(outline[:3]) + (alpha,),
                              width=max(1, int(round(ow * S))) if outline is not None else 0)

    def ball(self, x, y, z, r, color, layer=None, hl=True, alpha=255):
        cx, cy = self.P(x, y, z)
        self.ball2(cx, cy, r, color, layer=layer, hl=hl, alpha=alpha)

    def ball2(self, cx, cy, r, color, layer=None, hl=True, alpha=255):
        R = r * S
        self.ell(cx, cy, R, R, shade(color, 0.68), layer=layer, alpha=alpha)
        R2 = R * 0.82
        self.ell(cx - R * 0.1, cy - R * 0.13, R2, R2, color, layer=layer, alpha=alpha)
        if hl:
            R3 = R * 0.36
            self.ell(cx - R * 0.33, cy - R * 0.38, R3, R3, lighten(color, 0.22), layer=layer, alpha=alpha)

    def poly2(self, xy, color, layer=None, alpha=255):
        self.D(layer).polygon(xy, fill=tuple(color[:3]) + (alpha,))

    def line2(self, xy, color, w=1.0, layer=None, alpha=255):
        self.D(layer).line(xy, fill=tuple(color[:3]) + (alpha,), width=max(1, int(round(w * S))), joint="curve")

    # glow / shadow -------------------------------------------------------
    def glow(self, x, y, z, r, color, alpha=200):
        cx, cy = self.P(x, y, z)
        self.ell(cx, cy, r * S, r * S, color, layer="glow", alpha=alpha)

    def glow2(self, cx, cy, r, color, alpha=200):
        self.ell(cx, cy, r * S, r * S, color, layer="glow", alpha=alpha)

    def _shp(self, x, y, z=0.0):
        return self.P(x + SH_DIR[0] * z / ZS, y + SH_DIR[1] * z / ZS, 0)

    def sh_poly(self, pts, a=255):
        self.has_shadow = True
        self.sd.polygon([self.P(p[0], p[1], 0) for p in pts], fill=a)

    def sh_circle(self, cx, cy, r, a=255, height=0.0, segs=32):
        self.has_shadow = True
        pts = []
        for i in range(segs):
            t = TAU * i / segs
            x, y = cx + r * math.cos(t), cy + r * math.sin(t)
            pts.append(self.P(x, y, 0))
            if height:
                pts.append(self._shp(x, y, height))
        self.sd.polygon(convex_hull(pts) if height else pts, fill=a)

    def sh_prism(self, pts2, height, a=255):
        self.has_shadow = True
        pts = [self.P(x, y, 0) for x, y in pts2] + [self._shp(x, y, height) for x, y in pts2]
        self.sd.polygon(convex_hull(pts), fill=a)

    def sh_line(self, p, q, w, a=255):
        self.has_shadow = True
        self.sd.line([self._shp(*p), self._shp(*q)], fill=a, width=max(1, int(round(w * S))))

    def footprint_mask(self, grow=0.0):
        g = grow
        pts = [self.P(-g, -g), self.P(self.w + g, -g), self.P(self.w + g, self.h + g), self.P(-g, self.h + g)]
        m = Image.new("L", self.size, 0)
        ImageDraw.Draw(m).polygon(pts, fill=255)
        return m

    # output --------------------------------------------------------------
    def finalize(self, outline=True, shadow_alpha=0.30, oalpha=0.55, ocolor=(38, 28, 44), clip_shadow=True):
        base = self.layers["ground"].copy()
        if self.has_shadow:
            sh = self.shadow.filter(ImageFilter.GaussianBlur(1.6 * S))
            if clip_shadow:
                sh = ImageChops.multiply(sh, self.footprint_mask(0.02))
            layer = Image.new("RGBA", self.size, (22, 34, 40, 0))
            layer.putalpha(sh.point(lambda v: int(v * shadow_alpha)))
            base.alpha_composite(layer)
        obj = self.layers["obj"]
        if outline:
            a = obj.getchannel("A").point(lambda v: 255 if v > 60 else 0)
            dil = a.filter(ImageFilter.MaxFilter(2 * S + 1))
            ol = Image.new("RGBA", self.size, tuple(ocolor) + (0,))
            ol.putalpha(dil.point(lambda v: int(v * oalpha)))
            base.alpha_composite(ol)
        base.alpha_composite(obj)
        base.alpha_composite(self.layers["fx"])
        g = self.layers["glow"]
        if g.getbbox():
            base.alpha_composite(blur_rgba(g, 2.4 * S))
        return base.resize((self.W, self.H), Image.LANCZOS)


def crop_top(frames, margin=2):
    """Crop transparent rows off the top of a list of same-size frames (same
    amount for all so animation frames share one sourceSize)."""
    tops = []
    for im in frames:
        bb = im.getchannel("A").getbbox()
        tops.append(bb[1] if bb else im.size[1])
    t = max(0, min(tops) - margin)
    return [im.crop((0, t, im.size[0], im.size[1])) for im in frames]
