import { describe, expect, it } from 'vitest';
import { E, N, S, W, pathMask, straightLine } from './paths';

function grid(w: number, h: number, tiles: [number, number, number?][]): number[] {
  const g = new Array<number>(w * h).fill(0);
  for (const [x, y, k] of tiles) g[y * w + x] = k ?? 1;
  return g;
}

describe('pathMask', () => {
  it('is 0 for an isolated tile', () => {
    const g = grid(5, 5, [[2, 2]]);
    expect(pathMask(g, 5, 5, 2, 2)).toBe(0);
  });

  it('sets one bit per walkable neighbour', () => {
    const g = grid(5, 5, [[2, 2], [2, 1], [3, 2], [2, 3], [1, 2]]);
    expect(pathMask(g, 5, 5, 2, 2)).toBe(N | E | S | W);
    expect(pathMask(g, 5, 5, 2, 1)).toBe(S);
    expect(pathMask(g, 5, 5, 3, 2)).toBe(W);
    expect(pathMask(g, 5, 5, 2, 3)).toBe(N);
    expect(pathMask(g, 5, 5, 1, 2)).toBe(E);
  });

  it('connects paths and queues alike and ignores out-of-bounds', () => {
    const g = grid(3, 3, [[0, 0], [1, 0, 2], [0, 1]]);
    expect(pathMask(g, 3, 3, 0, 0)).toBe(E | S);
    expect(pathMask(g, 3, 3, 1, 0)).toBe(W);
  });

  it('builds a straight corridor', () => {
    const g = grid(4, 4, [[0, 1], [1, 1], [2, 1], [3, 1]]);
    expect(pathMask(g, 4, 4, 1, 1)).toBe(E | W);
    expect(pathMask(g, 4, 4, 3, 1)).toBe(W);
  });
});

describe('straightLine', () => {
  it('snaps to the dominant axis', () => {
    expect(straightLine(2, 2, 5, 3)).toEqual([[2, 2], [3, 2], [4, 2], [5, 2]]);
    expect(straightLine(2, 2, 3, 0)).toEqual([[2, 2], [2, 1], [2, 0]]);
    expect(straightLine(4, 4, 4, 4)).toEqual([[4, 4]]);
  });
});
