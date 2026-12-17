"""Compose a sample park scene from the packed spritesheet(s) -> assets/preview.png.

Uses only the JSON data (frame, spriteSourceSize, sourceSize, anchor), so it
also validates the atlas the way the client will read it.

Run:  assets/.venv/bin/python assets/tools/preview.py
"""
from __future__ import annotations

import json
import os
import random

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
ASSETS = os.path.join(ROOT, "client", "public", "assets")

N, E, S, W = 1, 2, 4, 8


def load_frames():
    manifest = json.load(open(os.path.join(ASSETS, "manifest.json")))
    frames = {}
    for js in manifest["sheets"]:
        data = json.load(open(os.path.join(ASSETS, js)))
        atlas = Image.open(os.path.join(ASSETS, data["meta"]["image"])).convert("RGBA")
        for key, fr in data["frames"].items():
            f = fr["frame"]
            img = atlas.crop((f["x"], f["y"], f["x"] + f["w"], f["y"] + f["h"]))
            frames[key] = (img, fr)
    return frames


def iso(tx, ty):
    return ((tx - ty) * 32, (tx + ty) * 16)


class Scene:
    def __init__(self, frames, mw, mh, top=200, margin=40):
        self.frames = frames
        self.mw, self.mh = mw, mh
        self.ox = mh * 32 + margin
        self.oy = top
        W = (mw + mh) * 32 + 2 * margin
        H = (mw + mh) * 16 + top + margin
        self.img = Image.new("RGBA", (W, H), (150, 200, 230, 255))
        self.queue = []

    def blit(self, key, px, py):
        """Place frame so its anchor lands on screen point (px, py) (iso space)."""
        img, fr = self.frames[key]
        ss, sss, a = fr["sourceSize"], fr["spriteSourceSize"], fr["anchor"]
        x = px - a["x"] * ss["w"] + sss["x"] + self.ox
        y = py - a["y"] * ss["h"] + sss["y"] + self.oy
        self.img.alpha_composite(img, (int(round(x)), int(round(y))))

    def tile(self, key, tx, ty):
        bx, by = iso(tx + 1, ty + 1)          # bottom vertex
        self.blit(key, bx, by)

    def obj(self, key, ox, oy, w=1, h=1, depth=None):
        bx, by = iso(ox + w, oy + h)
        d = depth if depth is not None else (ox + w + oy + h)
        self.queue.append((d, ox + w - (oy + h), lambda: self.blit(key, bx, by)))

    def guest(self, key, fx, fy, shirt):
        px, py = iso(fx, fy)

        def draw():
            self.blit(key, px, py)
            ov, fr = self.frames[key.replace("guest/", "guestshirt/")]
            tinted = Image.new("RGBA", ov.size, shirt + (0,))
            tinted.putalpha(ov.getchannel("A"))
            # multiply-tint: shirt overlay is white -> colour
            base_img, _ = self.frames[key]
            r = Image.new("RGBA", ov.size)
            r.alpha_composite(tinted)
            ss, sss, a = fr["sourceSize"], fr["spriteSourceSize"], fr["anchor"]
            x = px - a["x"] * ss["w"] + sss["x"] + self.ox
            y = py - a["y"] * ss["h"] + sss["y"] + self.oy
            # keep shading: multiply tint by underlying luminance
            region = self.img.crop((int(round(x)), int(round(y)), int(round(x)) + ov.width,
                                    int(round(y)) + ov.height)).convert("L")
            mul = Image.merge("RGB", [p.point(lambda v, c=c: v * c // 255) for p, c in
                                      zip([region] * 3, shirt)])
            mul.putalpha(ov.getchannel("A"))
            self.img.alpha_composite(mul, (int(round(x)), int(round(y))))

        self.queue.append((fx + fy, fx - fy, draw))

    def flush(self):
        for _, _, fn in sorted(self.queue, key=lambda q: (q[0], q[1])):
            fn()
        self.queue = []


def main():
    frames = load_frames()
    MW, MH = 22, 27
    terrain = [[0] * MW for _ in range(MH)]
    paths = [[0] * MW for _ in range(MH)]
    for y in range(2, 6):
        for x in range(0, 4):
            terrain[y][x] = 1
    terrain[1][1] = terrain[1][2] = terrain[6][1] = 1
    # path network
    for y in range(2, 27):
        paths[y][10] = 1
    for x in range(1, 21):
        paths[7][x] = 1
        paths[15][x] = 1
        paths[25][x] = 1
    # queues
    for (x, y) in ((15, 23), (16, 23), (17, 23), (17, 24), (4, 23), (4, 24)):
        paths[y][x] = 2
    paths[14][19] = 1     # little dead-end stub
    for (x, y) in ((7, 17), (7, 18), (8, 18)):
        paths[y][x] = 2  # free-standing queue snake to show more masks

    rides = [("carousel", 5, 12, 3, 3), ("spin_cups", 12, 12, 3, 3), ("drop_tower", 16, 13, 2, 2),
             ("sky_wheel", 5, 3, 4, 4), ("ghost_manor", 12, 3, 4, 4), ("log_splash", 1, 19, 6, 4),
             ("timber_twister", 12, 17, 8, 6)]
    shops = [("burger_stall", 2, 14), ("drink_stall", 3, 14), ("ice_cream", 11, 6), ("souvenir", 9, 6),
             ("toilets", 18, 14), ("info_kiosk", 11, 24), ("burger_stall", 9, 24)]
    scenery = [("iron_fence", x, 2) for x in range(11, 17)] + [
        ("dead_tree", 11, 4), ("gravestone", 16, 4), ("gravestone", 16, 5), ("spooky_lantern", 16, 6),
        ("spooky_lantern", 11, 2), ("dead_tree", 17, 3),
        ("palm_tree", 0, 19), ("palm_tree", 0, 22), ("fern", 7, 19), ("tiki_torch", 3, 23), ("tiki_torch", 5, 23),
        ("jungle_rock", 7, 21), ("fern", 0, 21), ("palm_tree", 7, 22),
        ("oak_tree", 9, 9), ("oak_tree", 11, 11), ("oak_tree", 4, 9), ("oak_tree", 19, 9), ("oak_tree", 20, 18),
        ("lamp_post", 9, 13), ("lamp_post", 11, 18), ("lamp_post", 9, 21), ("bench", 12, 16), ("bench", 4, 16),
        ("flower_bed", 9, 12), ("flower_bed", 11, 14), ("flower_bed", 8, 16), ("flower_bed", 12, 8),
        ("bench", 14, 8), ("lamp_post", 1, 8), ("oak_tree", 0, 10), ("fern", 1, 12), ("flower_bed", 11, 21),
    ]
    sc = Scene(frames, MW, MH)
    rng = random.Random(4)
    for y in range(MH):
        for x in range(MW):
            if terrain[y][x] == 1:
                sc.tile("terrain/water/0", x, y)
            else:
                v = rng.choices([0, 1, 2, 3], [6, 1, 2, 1])[0]
                sc.tile(f"terrain/grass/{v}", x, y)

    def walk(x, y):
        return 0 <= x < MW and 0 <= y < MH and paths[y][x] > 0

    for y in range(MH):
        for x in range(MW):
            if paths[y][x]:
                m = (N if walk(x, y - 1) else 0) | (E if walk(x + 1, y) else 0) | \
                    (S if walk(x, y + 1) else 0) | (W if walk(x - 1, y) else 0)
                kind = "path" if paths[y][x] == 1 else "queue"
                if kind == "path":
                    sc.tile(f"path/{kind}/{m}", x, y)
                else:
                    sc.obj(f"path/queue/{m}", x, y, depth=x + y + 0.5)
    sc.tile("ui/cursor_ok/0", 14, 10)
    sc.tile("ui/cursor_bad/0", 15, 10)
    for i, (key, x, y, w, h) in enumerate(rides):
        sc.obj(f"ride/{key}/{i % 4}", x, y, w, h)
    for key, x, y in shops:
        sc.obj(f"shop/{key}/0", x, y)
    for key, x, y in scenery:
        sc.obj(f"scenery/{key}/0", x, y)
    sc.obj("ui/entrance/0", 10, 26)
    shirts = [(230, 70, 70), (70, 130, 230), (250, 200, 60), (90, 190, 110), (200, 110, 220), (255, 255, 255),
              (255, 150, 60)]
    gpos = [(10.5, 9.3, "se"), (10.4, 12.2, "nw"), (6.6, 15.5, "sw"), (13.2, 15.4, "ne"), (3.5, 7.5, "se"),
            (15.5, 7.6, "sw"), (10.6, 19.5, "se"), (10.4, 22.5, "ne"), (5.5, 25.5, "sw"), (16.6, 25.4, "ne"),
            (15.5, 23.5, "se"), (16.5, 23.5, "se"), (17.5, 24.3, "sw"), (10.5, 25.7, "nw"), (2.5, 15.4, "nw"),
            (18.4, 15.6, "se")]
    for i, (fx, fy, d) in enumerate(gpos):
        sc.guest(f"guest/{d}/{i % 4}", fx, fy, shirts[i % len(shirts)])
    sc.flush()
    out = os.path.join(ROOT, "assets", "preview.png")
    sc.img.convert("RGB").save(out)
    print("wrote", out, sc.img.size)

if __name__ == "__main__":
    main()
