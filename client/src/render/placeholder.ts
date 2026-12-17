import { Graphics } from 'pixi.js';

// Runtime placeholder art: simple shaded isometric shapes, drawn relative to the footprint's
// bottom vertex at (0, 0). Used for any frame the atlas does not provide.

const HW = 32;
const HH = 16;
type P = [number, number];

export function shade(color: number, f: number): number {
  const r = Math.min(255, Math.round(((color >> 16) & 255) * f));
  const g = Math.min(255, Math.round(((color >> 8) & 255) * f));
  const b = Math.min(255, Math.round((color & 255) * f));
  return (r << 16) | (g << 8) | b;
}

/** Corners of a w×h footprint (optionally inset by i tiles and lifted by z px): bottom, right, top, left. */
function corners(w: number, h: number, z = 0, i = 0): { B: P; R: P; T: P; L: P } {
  const ww = w - 2 * i;
  const hh = h - 2 * i;
  const oy = -2 * i * HH - z;
  return {
    B: [0, oy],
    R: [hh * HW, oy - hh * HH],
    T: [(hh - ww) * HW, oy - (ww + hh) * HH],
    L: [-ww * HW, oy - ww * HH],
  };
}

const flat = (...pts: P[]) => pts.flat();
const up = (p: P, z: number): P => [p[0], p[1] - z];

function diamond(g: Graphics, w: number, h: number, color: number, alpha = 1, z = 0, i = 0): void {
  const c = corners(w, h, z, i);
  g.poly(flat(c.B, c.R, c.T, c.L)).fill({ color, alpha });
}

/** Shaded box: top light, left mid, right dark. */
function block(g: Graphics, w: number, h: number, height: number, color: number, i = 0, z = 0): void {
  const c = corners(w, h, z, i);
  g.poly(flat(c.L, c.B, up(c.B, height), up(c.L, height))).fill(shade(color, 0.78));
  g.poly(flat(c.B, c.R, up(c.R, height), up(c.B, height))).fill(shade(color, 0.6));
  g.poly(flat(up(c.B, height), up(c.R, height), up(c.T, height), up(c.L, height))).fill(color);
  g.poly(flat(up(c.B, height), up(c.R, height), up(c.T, height), up(c.L, height))).stroke({ width: 1, color: shade(color, 1.15), alpha: 0.6 });
}

/** Pyramid roof on top of a box. */
function roof(g: Graphics, w: number, h: number, base: number, rise: number, color: number, i = 0): void {
  const c = corners(w, h, base, i);
  const apex: P = [(c.T[0] + c.B[0]) / 2, (c.T[1] + c.B[1]) / 2 - rise];
  g.poly(flat(c.L, c.B, apex)).fill(shade(color, 0.85));
  g.poly(flat(c.B, c.R, apex)).fill(shade(color, 0.65));
}

function centre(w: number, h: number, z = 0): P {
  return [((h - w) / 2) * HW, (-(w + h) / 2) * HH - z];
}

const GRASS = [0x8fcf6a, 0x88c964, 0x96d473, 0x8acb67];

function drawTerrain(g: Graphics, name: string, frame: number): void {
  if (name === 'water') {
    diamond(g, 1, 1, 0x58b4de);
    g.moveTo(-14, -14).lineTo(-4, -18).stroke({ width: 1.5, color: 0xbfe7f7, alpha: 0.8 });
    g.moveTo(4, -12).lineTo(14, -16).stroke({ width: 1.5, color: 0xbfe7f7, alpha: 0.6 });
    return;
  }
  const base = GRASS[frame % 4];
  diamond(g, 1, 1, base);
  const c = corners(1, 1);
  g.poly(flat(c.B, c.R, c.T, c.L)).stroke({ width: 1, color: shade(base, 0.9), alpha: 0.5 });
  // a few tufts
  const seeds = [[-10, -14], [8, -20], [3, -9], [-2, -24], [14, -15]];
  seeds.forEach(([x, y], k) => {
    if ((k + frame) % 2 === 0) g.circle(x, y, 1.4).fill({ color: shade(base, 1.18), alpha: 0.9 });
  });
}

function drawPath(g: Graphics, kind: string, mask: number): void {
  const queue = kind === 'queue';
  const fill = queue ? 0xc6d3ea : 0xead7ae;
  const curb = queue ? 0x6f83b3 : 0xb7976a;
  const c = corners(1, 1);
  g.poly(flat(c.B, c.R, c.T, c.L)).fill(fill);
  // paving speckles
  for (const [x, y] of [[-8, -16], [6, -12], [10, -20], [-3, -22], [0, -8]]) {
    g.circle(x, y, 1).fill({ color: shade(fill, 0.9), alpha: 0.8 });
  }
  const edges: [number, P, P][] = [
    [1, c.T, c.R], // N
    [2, c.R, c.B], // E
    [4, c.B, c.L], // S
    [8, c.L, c.T], // W
  ];
  const mid: P = [0, -HH];
  for (const [bit, a, b] of edges) {
    if (!(mask & bit)) {
      g.moveTo(a[0], a[1]).lineTo(b[0], b[1]).stroke({ width: 3, color: curb });
      if (queue) {
        for (const p of [a, b]) g.circle(p[0], p[1] - 4, 1.8).fill(0x3d4f7c);
      }
    } else if (queue) {
      const m: P = [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2];
      g.moveTo(mid[0], mid[1]).lineTo(m[0], m[1]).stroke({ width: 2, color: 0x8296c4, alpha: 0.7 });
    }
  }
}

const RIDE_COLORS: Record<string, [number, number, number]> = {
  // base, body, roof
  carousel: [0xf3d27a, 0xfff4dc, 0xe8655a],
  spin_cups: [0xb9e3f5, 0xf7a8c4, 0x7cc7e8],
  sky_wheel: [0xdedede, 0xf5b942, 0x4d9de0],
  drop_tower: [0xc9c9d6, 0x7b6cd9, 0xf25f5c],
  log_splash: [0x6ab7e0, 0x9c6b3f, 0x5d9e4a],
  timber_twister: [0xc79a62, 0x8a5a2b, 0xe8655a],
  ghost_manor: [0x6d5a8a, 0x4a3b63, 0x2f2540],
};

function lights(g: Graphics, w: number, h: number, frame: number, z: number): void {
  const c = corners(w, h, z);
  const pts: P[] = [c.L, c.B, c.R, c.T];
  pts.forEach((p, k) => {
    const on = (k + frame) % 4 === 0;
    g.circle(p[0], p[1], on ? 3 : 2).fill(on ? 0xfff27a : 0xd8b04a);
  });
}

function drawRide(g: Graphics, key: string, w: number, h: number, frame: number): void {
  const [baseC, bodyC, roofC] = RIDE_COLORS[key] ?? [0xd8d0c0, 0xf0a860, 0x5aa9e6];
  const [cx, cy] = centre(w, h);
  switch (key) {
    case 'sky_wheel': {
      block(g, w, h, 6, baseC, 0.1);
      const r = Math.min(w, h) * 22;
      const ccy = cy - 6 - r - 8;
      g.moveTo(cx - 14, cy - 6).lineTo(cx, ccy).lineTo(cx + 14, cy - 6).stroke({ width: 4, color: 0x8a8a9a });
      g.circle(cx, ccy, r).stroke({ width: 4, color: bodyC });
      for (let k = 0; k < 8; k++) {
        const a = (k / 8) * Math.PI * 2 + frame * (Math.PI / 16);
        const px = cx + Math.cos(a) * r;
        const py = ccy + Math.sin(a) * r;
        g.moveTo(cx, ccy).lineTo(px, py).stroke({ width: 1.5, color: shade(bodyC, 0.8) });
        g.roundRect(px - 5, py - 3, 10, 9, 3).fill(k % 2 ? roofC : 0xe8655a);
      }
      g.circle(cx, ccy, 4).fill(0x555566);
      break;
    }
    case 'drop_tower': {
      block(g, w, h, 6, baseC, 0.1);
      block(g, w, h, 120, bodyC, 0.7, 6);
      const lift = [20, 60, 100, 50][frame % 4];
      block(g, w, h, 12, roofC, 0.45, 6 + lift);
      roof(g, w, h, 126, 14, 0xf5d547, 0.7);
      break;
    }
    case 'spin_cups': {
      block(g, w, h, 6, baseC, 0.05);
      diamond(g, w, h, shade(baseC, 1.08), 1, 6, 0.3);
      for (let k = 0; k < 3; k++) {
        const a = (k / 3) * Math.PI * 2 + frame * (Math.PI / 6);
        const px = cx + Math.cos(a) * w * 12;
        const py = cy - 8 + Math.sin(a) * h * 6;
        const col = [bodyC, roofC, 0xf5d547][k];
        g.ellipse(px, py - 6, 13, 7).fill(shade(col, 0.75));
        g.ellipse(px, py - 10, 13, 6).fill(col);
        g.ellipse(px, py - 10, 8, 3.5).fill(shade(col, 0.6));
      }
      break;
    }
    case 'log_splash': {
      block(g, w, h, 10, 0x9c7a55, 0);
      diamond(g, w, h, baseC, 1, 10, 0.3);
      block(g, 2, 2, 50, roofC, 0.1, 0);
      const t = frame / 4;
      const lx = cx + (t - 0.5) * w * 24;
      const ly = cy - 18 + (t - 0.5) * 10;
      g.roundRect(lx - 14, ly - 6, 28, 10, 5).fill(bodyC);
      g.circle(lx + 10, ly - 4, 3).fill(0xffe1c4);
      if (frame === 3) g.circle(lx + 16, ly - 10, 6).fill({ color: 0xffffff, alpha: 0.8 });
      break;
    }
    case 'timber_twister': {
      block(g, w, h, 4, 0xb5a37f, 0);
      const pts: P[] = [];
      for (let k = 0; k <= 16; k++) {
        const t = k / 16;
        const a = t * Math.PI * 2;
        pts.push([cx + Math.cos(a) * w * 24, cy - 4 + Math.sin(a) * h * 12 - 40 - Math.sin(a * 2) * 20]);
      }
      for (const [x, y] of pts) g.moveTo(x, y).lineTo(x, y + 44 + (cy - 4 - y) * 0).stroke({ width: 2, color: shade(bodyC, 0.9) });
      g.moveTo(pts[0][0], pts[0][1]);
      for (const p of pts.slice(1)) g.lineTo(p[0], p[1]);
      g.stroke({ width: 4, color: bodyC });
      const car = pts[(frame * 4) % pts.length];
      g.roundRect(car[0] - 9, car[1] - 9, 18, 8, 3).fill(roofC);
      break;
    }
    case 'ghost_manor': {
      block(g, w, h, 4, 0x5b6b4a, 0);
      block(g, w, h, 46, bodyC, 0.35, 4);
      roof(g, w, h, 50, 34, roofC, 0.3);
      const c = corners(w, h, 4, 0.35);
      for (let k = 1; k <= 3; k++) {
        const t = k / 4;
        const x = c.L[0] + (c.B[0] - c.L[0]) * t;
        const y = c.L[1] + (c.B[1] - c.L[1]) * t - 26;
        const lit = (k + frame) % 3 === 0;
        g.rect(x - 3, y - 6, 6, 9).fill(lit ? 0xffe27a : 0x2a2238);
      }
      break;
    }
    default: {
      // carousel and anything unknown: platform, canopy on posts, cone roof
      block(g, w, h, 8, baseC, 0.05);
      block(g, w, h, 26, bodyC, 0.85, 8);
      roof(g, w, h, 34, 30, roofC, 0.25);
      const c = corners(w, h, 8, 0.3);
      for (const p of [c.L, c.B, c.R]) g.moveTo(p[0], p[1]).lineTo(p[0], p[1] - 26).stroke({ width: 2, color: 0xd9b45a });
      for (let k = 0; k < 4; k++) {
        const a = (k / 4) * Math.PI * 2 + (frame * Math.PI) / 8;
        const px = cx + Math.cos(a) * w * 10;
        const py = cy - 14 + Math.sin(a) * h * 5;
        g.ellipse(px, py, 5, 4).fill(k % 2 ? 0xffffff : 0xf5c26b);
      }
    }
  }
  lights(g, w, h, frame, 6);
}

const SHOP_COLORS: Record<string, number> = {
  burger_stall: 0xe2574c,
  drink_stall: 0x3fa7d6,
  ice_cream: 0xf48fb1,
  souvenir: 0x9b6bd6,
  toilets: 0x6fbf73,
  info_kiosk: 0xf2b134,
};

function drawShop(g: Graphics, key: string): void {
  const col = SHOP_COLORS[key] ?? 0xf08a5d;
  block(g, 1, 1, 22, 0xfff2dc, 0.18);
  // striped awning
  const c = corners(1, 1, 22, 0.08);
  g.poly(flat(c.L, c.B, up(c.B, 8), up(c.L, 8))).fill(col);
  g.poly(flat(c.B, c.R, up(c.R, 8), up(c.B, 8))).fill(shade(col, 0.75));
  g.poly(flat(up(c.B, 8), up(c.R, 8), up(c.T, 8), up(c.L, 8))).fill(shade(col, 1.12));
  for (let k = 1; k < 4; k += 2) {
    const t0 = k / 4;
    const t1 = (k + 1) / 4;
    const a: P = [c.L[0] + (c.B[0] - c.L[0]) * t0, c.L[1] + (c.B[1] - c.L[1]) * t0];
    const b: P = [c.L[0] + (c.B[0] - c.L[0]) * t1, c.L[1] + (c.B[1] - c.L[1]) * t1];
    g.poly(flat(a, b, up(b, 8), up(a, 8))).fill(0xffffff);
  }
  const [cx, cy] = centre(1, 1, 38);
  g.circle(cx, cy - 6, 6).fill(0xffffff).stroke({ width: 2, color: col });
}

function tree(g: Graphics, trunk: number, canopy: number, size: number, cy: number): void {
  g.rect(-2, cy - 14, 4, 14).fill(trunk);
  g.circle(0, cy - 14 - size * 0.7, size).fill(shade(canopy, 0.8));
  g.circle(-size * 0.3, cy - 16 - size, size * 0.75).fill(canopy);
  g.circle(size * 0.35, cy - 14 - size * 0.9, size * 0.55).fill(shade(canopy, 1.12));
}

function drawScenery(g: Graphics, key: string): void {
  const cy = -HH;
  // soft ground shadow
  g.ellipse(0, cy, 12, 5).fill({ color: 0x000000, alpha: 0.12 });
  switch (key) {
    case 'oak_tree':
      tree(g, 0x7a5230, 0x4f9d3a, 12, cy);
      break;
    case 'palm_tree':
      g.moveTo(0, cy).quadraticCurveTo(4, cy - 20, 2, cy - 36).stroke({ width: 4, color: 0x9c7340 });
      for (let k = 0; k < 5; k++) {
        const a = -Math.PI / 2 + (k - 2) * 0.7;
        g.moveTo(2, cy - 36).quadraticCurveTo(2 + Math.cos(a) * 14, cy - 44 + Math.sin(a) * 6, 2 + Math.cos(a) * 18, cy - 30 + Math.sin(a) * 2).stroke({ width: 4, color: 0x3f9b4a });
      }
      break;
    case 'fern':
      for (let k = 0; k < 6; k++) {
        const a = Math.PI + (k / 5) * Math.PI;
        g.moveTo(0, cy).quadraticCurveTo(Math.cos(a) * 6, cy - 10, Math.cos(a) * 12, cy + Math.sin(a) * 12).stroke({ width: 3, color: k % 2 ? 0x2f8a3c : 0x48a852 });
      }
      break;
    case 'tiki_torch':
      g.rect(-2, cy - 26, 4, 26).fill(0x8a5a2b);
      g.ellipse(0, cy - 30, 5, 7).fill(0xf28c28);
      g.ellipse(0, cy - 31, 2.5, 4).fill(0xffe27a);
      break;
    case 'jungle_rock':
      g.ellipse(0, cy - 6, 13, 9).fill(0x8b8f87);
      g.ellipse(-3, cy - 9, 8, 5).fill(0xa5aaa0);
      g.circle(6, cy - 12, 3).fill(0x4f9d3a);
      break;
    case 'dead_tree':
      g.moveTo(0, cy).lineTo(0, cy - 30).stroke({ width: 4, color: 0x4b3a30 });
      g.moveTo(0, cy - 18).lineTo(-10, cy - 28).stroke({ width: 2.5, color: 0x4b3a30 });
      g.moveTo(0, cy - 24).lineTo(9, cy - 34).stroke({ width: 2.5, color: 0x4b3a30 });
      g.moveTo(-10, cy - 28).lineTo(-13, cy - 34).stroke({ width: 1.5, color: 0x4b3a30 });
      break;
    case 'gravestone':
      g.roundRect(-7, cy - 18, 14, 18, 6).fill(0x9a9aa6);
      g.rect(-7, cy - 4, 14, 4).fill(0x7c7c88);
      g.moveTo(0, cy - 14).lineTo(0, cy - 7).moveTo(-3, cy - 11).lineTo(3, cy - 11).stroke({ width: 1.5, color: 0x5d5d6a });
      break;
    case 'spooky_lantern':
      g.rect(-1.5, cy - 24, 3, 24).fill(0x3a3346);
      g.circle(0, cy - 28, 9).fill({ color: 0xb48cff, alpha: 0.25 });
      g.roundRect(-5, cy - 34, 10, 12, 3).fill(0x8e63d9);
      g.circle(0, cy - 28, 3).fill(0xe7d6ff);
      break;
    case 'iron_fence':
      for (let k = -2; k <= 2; k++) g.moveTo(k * 6, cy - 2 + k * 3).lineTo(k * 6, cy - 18 + k * 3).stroke({ width: 2, color: 0x2e2e38 });
      g.moveTo(-14, cy - 7).lineTo(14, cy + 7).stroke({ width: 2, color: 0x2e2e38 });
      g.moveTo(-14, cy - 15).lineTo(14, cy - 1).stroke({ width: 2, color: 0x2e2e38 });
      break;
    case 'flower_bed': {
      block(g, 1, 1, 5, 0x8a6142, 0.2);
      const cols = [0xf26b8a, 0xffd166, 0xffffff, 0xb57cf2];
      [[-8, -18], [0, -22], [8, -18], [0, -14], [-4, -20], [4, -16]].forEach(([x, y], k) =>
        g.circle(x, y - 4, 2.6).fill(cols[k % cols.length]),
      );
      break;
    }
    case 'lamp_post':
      g.rect(-1.5, cy - 34, 3, 34).fill(0x3d4659);
      g.circle(0, cy - 36, 8).fill({ color: 0xfff2a8, alpha: 0.3 });
      g.circle(0, cy - 36, 4).fill(0xfff2a8);
      break;
    case 'bench':
      block(g, 1, 1, 4, 0x6b4a2f, 0.3, 4);
      g.moveTo(-10, cy - 10).lineTo(6, cy - 18).stroke({ width: 3, color: 0x8a5f3c });
      break;
    default:
      tree(g, 0x7a5230, 0x5aa94a, 10, cy);
  }
}

const SKIN = 0xf1c7a0;

function drawGuest(g: Graphics, dir: string, frame: number): void {
  const back = dir === 'ne' || dir === 'nw';
  const flip = dir === 'nw' || dir === 'sw' ? -1 : 1;
  const swing = [0, 2, 0, -2][frame % 4];
  g.ellipse(0, 0, 5, 2).fill({ color: 0x000000, alpha: 0.18 });
  // legs
  g.rect(-3 + swing * 0.5 * flip, -7, 2.4, 7).fill(0x3d4a6b);
  g.rect(0.6 - swing * 0.5 * flip, -7, 2.4, 7).fill(0x3d4a6b);
  // shirt (white so it can be tinted)
  g.roundRect(-4, -15, 8, 9, 3).fill(0xffffff);
  g.rect(-5 + (flip > 0 ? 0 : 8), -14 + swing * 0.3, 1.6, 5).fill(0xffffff);
  // head
  g.circle(0, -18.5, 3.6).fill(SKIN);
  if (back) g.circle(0, -19.3, 3.6).fill(0x5b3a24);
  else {
    g.arc(0, -19.5, 3.7, Math.PI, Math.PI * 2).fill(0x5b3a24);
    g.circle(1.3 * flip, -18.4, 0.6).fill(0x2b2b2b);
  }
}

function drawUi(g: Graphics, name: string): void {
  const c = corners(1, 1);
  if (name === 'cursor_ok' || name === 'cursor_bad') {
    const col = name === 'cursor_ok' ? 0x4ad06a : 0xf0525a;
    g.poly(flat(c.B, c.R, c.T, c.L)).fill({ color: col, alpha: 0.35 }).stroke({ width: 2, color: col, alpha: 0.95 });
    return;
  }
  if (name === 'entrance') {
    const postH = 48;
    for (const p of [c.L, c.R]) {
      block2(g, p, postH, 0xe8655a);
    }
    g.poly(flat(up(c.L, postH), up(c.R, postH), up(c.R, postH + 14), up(c.L, postH + 14))).fill(0xfff2dc).stroke({ width: 2, color: 0xe8655a });
    g.circle(0, -HH - postH - 12, 7).fill(0xffd166).stroke({ width: 2, color: 0xe8655a });
    for (const [x, col] of [[-22, 0xff7a59], [22, 0x4d9de0]] as const) {
      g.moveTo(x, -postH - 14 - (x < 0 ? 4 : 0)).lineTo(x, -postH - 30).stroke({ width: 1.5, color: 0x555555 });
      g.poly([x, -postH - 30, x + 10, -postH - 26, x, -postH - 22]).fill(col);
    }
    return;
  }
  diamond(g, 1, 1, 0xffffff, 0.5);
}

function block2(g: Graphics, p: P, height: number, color: number): void {
  g.rect(p[0] - 3, p[1] - height, 6, height).fill(color);
  g.rect(p[0], p[1] - height, 3, height).fill(shade(color, 0.7));
  g.circle(p[0], p[1] - height, 4).fill(0xffd166);
}

/** Draw the placeholder for a frame key. Origin (0,0) = bottom vertex of the footprint. */
export function drawPlaceholder(key: string, w: number, h: number): Graphics {
  const g = new Graphics();
  const parts = key.split('/');
  const [kind, name, f] = parts;
  const frame = Number(f ?? 0) || 0;
  switch (kind) {
    case 'terrain':
      drawTerrain(g, name, frame);
      break;
    case 'path':
      drawPath(g, name, frame);
      break;
    case 'ride':
      drawRide(g, name, w, h, frame);
      break;
    case 'shop':
      drawShop(g, name);
      break;
    case 'scenery':
      drawScenery(g, name);
      break;
    case 'guest':
      drawGuest(g, name, frame);
      break;
    case 'ui':
      drawUi(g, name);
      break;
    default:
      diamond(g, w, h, 0xff00ff, 0.6);
  }
  return g;
}
