import { describe, expect, it } from 'vitest';
import { depthOf, footprintAnchor, footprintSpriteAnchor, indexToTile, iso, tileCenter, tileIndex, unIso, worldToTile } from './iso';

describe('iso', () => {
  it('projects the top corner of tiles', () => {
    expect(iso(0, 0)).toEqual({ x: 0, y: 0 });
    expect(iso(1, 0)).toEqual({ x: 32, y: 16 });
    expect(iso(0, 1)).toEqual({ x: -32, y: 16 });
    expect(iso(20, 39)).toEqual({ x: -608, y: 944 });
  });

  it('round-trips through the inverse', () => {
    for (let x = -3; x < 42; x += 1.25) {
      for (let y = -2; y < 41; y += 0.75) {
        const p = iso(x, y);
        const q = unIso(p.x, p.y);
        expect(q.x).toBeCloseTo(x, 9);
        expect(q.y).toBeCloseTo(y, 9);
      }
    }
  });

  it('finds the tile containing a tile centre', () => {
    for (let x = 0; x < 40; x += 3) {
      for (let y = 0; y < 40; y += 7) {
        const c = tileCenter(x, y);
        expect(worldToTile(c.x, c.y)).toEqual({ x, y });
      }
    }
  });

  it('places footprints at their bottom vertex and anchors sprites accordingly', () => {
    expect(footprintAnchor(5, 5, 3, 3)).toEqual(iso(8, 8));
    expect(footprintSpriteAnchor(1, 1)).toEqual({ x: 0.5, y: 1 });
    expect(footprintSpriteAnchor(6, 4)).toEqual({ x: 0.6, y: 1 });
  });

  it('sorts objects further front later', () => {
    expect(depthOf(0, 0)).toBeLessThan(depthOf(1, 0));
    expect(depthOf(0, 1)).toBeLessThan(depthOf(1, 1));
    expect(depthOf(0, 0, 3, 3)).toBeGreaterThan(depthOf(1, 1));
    expect(depthOf(1, 0)).toBeGreaterThan(depthOf(0, 1)); // same diagonal, larger x later
  });

  it('converts tile indices', () => {
    expect(tileIndex(3, 2, 40)).toBe(83);
    expect(indexToTile(83, 40)).toEqual({ x: 3, y: 2 });
  });
});
