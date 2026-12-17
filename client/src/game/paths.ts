import type { Tile } from '../api';

// Autotile mask bits: neighbour is walkable. N = -y, E = +x, S = +y, W = -x.
export const N = 1;
export const E = 2;
export const S = 4;
export const W = 8;

/** Mask for tile (x, y) given a flat paths array (0 none, 1 path, 2 queue). Any walkable neighbour connects. */
export function pathMask(paths: ArrayLike<number>, w: number, h: number, x: number, y: number): number {
  const at = (tx: number, ty: number) => tx >= 0 && ty >= 0 && tx < w && ty < h && paths[ty * w + tx] > 0;
  let m = 0;
  if (at(x, y - 1)) m |= N;
  if (at(x + 1, y)) m |= E;
  if (at(x, y + 1)) m |= S;
  if (at(x - 1, y)) m |= W;
  return m;
}

/** Straight line of tiles from a to b, snapped to the dominant axis (path drag tool). */
export function straightLine(ax: number, ay: number, bx: number, by: number): Tile[] {
  const dx = bx - ax;
  const dy = by - ay;
  const tiles: Tile[] = [];
  if (Math.abs(dx) >= Math.abs(dy)) {
    const step = dx >= 0 ? 1 : -1;
    for (let x = ax; x !== bx + step; x += step) tiles.push([x, ay]);
  } else {
    const step = dy >= 0 ? 1 : -1;
    for (let y = ay; y !== by + step; y += step) tiles.push([ax, y]);
  }
  return tiles;
}
