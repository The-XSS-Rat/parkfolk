// Isometric 2:1 projection. iso(tx, ty) is the TOP corner of tile (tx, ty), in world pixels.
export const TILE_W = 64;
export const TILE_H = 32;
const HW = TILE_W / 2;
const HH = TILE_H / 2;

export interface Point {
  x: number;
  y: number;
}

export function iso(tx: number, ty: number): Point {
  return { x: (tx - ty) * HW, y: (tx + ty) * HH };
}

/** Inverse of iso(): fractional tile coordinates for a world pixel. */
export function unIso(wx: number, wy: number): Point {
  const a = wx / HW;
  const b = wy / HH;
  return { x: (a + b) / 2, y: (b - a) / 2 };
}

/** Integer tile containing the world pixel. */
export function worldToTile(wx: number, wy: number): Point {
  const p = unIso(wx, wy);
  return { x: Math.floor(p.x), y: Math.floor(p.y) };
}

/** Centre of tile (tx, ty) in world pixels. */
export function tileCenter(tx: number, ty: number): Point {
  return iso(tx + 0.5, ty + 0.5);
}

/** Screen anchor point of an object with footprint w×h at (x, y): the footprint's bottom vertex. */
export function footprintAnchor(x: number, y: number, w: number, h: number): Point {
  return iso(x + w, y + h);
}

/** Depth key for sorting: back-to-front by (x+w-1)+(y+h-1), then x. */
export function depthOf(x: number, y: number, w = 1, h = 1): number {
  return ((x + w - 1) + (y + h - 1)) * 1024 + (x + w - 1);
}

/** Sprite anchor for an object footprint (matches atlas convention): x = w/(w+h), y = 1. */
export function footprintSpriteAnchor(w: number, h: number): Point {
  return { x: w / (w + h), y: 1 };
}

export function tileIndex(x: number, y: number, w: number): number {
  return y * w + x;
}

export function indexToTile(i: number, w: number): Point {
  return { x: i % w, y: Math.floor(i / w) };
}
