import type { Catalog, CatalogItem, ParkState, PlacedObject, Tile } from '../api';

// Client-side precheck mirroring the server's placement rules (the server stays the source of truth).

export interface Check {
  ok: boolean;
  reason: string;
  cost: number;
}

const OK = (cost: number): Check => ({ ok: true, reason: '', cost });
const BAD = (reason: string, cost = 0): Check => ({ ok: false, reason, cost });

export function inBounds(park: ParkState, x: number, y: number): boolean {
  return x >= 0 && y >= 0 && x < park.w && y < park.h;
}

export function isWater(park: ParkState, x: number, y: number): boolean {
  return (park.terrain?.[y * park.w + x] ?? 0) === 1;
}

/** Map tile index → object occupying it. */
export function occupancy(park: ParkState, items: (key: string) => CatalogItem | undefined): Map<number, PlacedObject> {
  const occ = new Map<number, PlacedObject>();
  for (const o of park.objects) {
    const it = items(o.key);
    const w = it?.w ?? 1;
    const h = it?.h ?? 1;
    for (let dy = 0; dy < h; dy++) for (let dx = 0; dx < w; dx++) occ.set((o.y + dy) * park.w + (o.x + dx), o);
  }
  return occ;
}

/** Entrance path tiles that can never be removed: (ex, ey-3 .. ey). */
export function fixedPathTiles(catalog: Catalog | null): Set<string> {
  const [ex, ey] = catalog?.map.entrance ?? [20, 39];
  const s = new Set<string>();
  for (let y = ey - 3; y <= ey; y++) s.add(`${ex},${y}`);
  return s;
}

export function checkPlace(
  park: ParkState,
  item: CatalogItem,
  x: number,
  y: number,
  occ: Map<number, PlacedObject>,
): Check {
  if (park.available && !park.available.includes(item.key)) return BAD('Locked — unlock it with points', item.cost);
  for (let dy = 0; dy < item.h; dy++) {
    for (let dx = 0; dx < item.w; dx++) {
      const tx = x + dx;
      const ty = y + dy;
      if (!inBounds(park, tx, ty)) return BAD('Out of bounds', item.cost);
      if (isWater(park, tx, ty)) return BAD('Cannot build on water', item.cost);
      const i = ty * park.w + tx;
      if (occ.has(i)) return BAD('Something is already here', item.cost);
      if (park.paths[i] > 0) return BAD('Cannot build on a path', item.cost);
    }
  }
  if (park.money < item.cost) return BAD('Not enough money', item.cost);
  return OK(item.cost);
}

/** Tiles that would actually change when laying `kind` along `tiles`. */
export function pathTilesToBuild(park: ParkState, tiles: Tile[], kind: 'path' | 'queue'): Tile[] {
  const want = kind === 'queue' ? 2 : 1;
  return tiles.filter(([x, y]) => inBounds(park, x, y) && park.paths[y * park.w + x] !== want);
}

export function checkBuildPath(
  park: ParkState,
  tiles: Tile[],
  kind: 'path' | 'queue',
  catalog: Catalog | null,
  occ: Map<number, PlacedObject>,
): Check {
  const unit = kind === 'queue' ? (catalog?.queue_cost ?? 15) : (catalog?.path_cost ?? 10);
  for (const [x, y] of tiles) {
    if (!inBounds(park, x, y)) return BAD('Out of bounds');
    if (isWater(park, x, y)) return BAD('Cannot build on water');
    if (occ.has(y * park.w + x)) return BAD('Something is in the way');
  }
  const todo = pathTilesToBuild(park, tiles, kind);
  const cost = todo.length * unit;
  if (todo.length === 0) return BAD('Already built', 0);
  if (park.money < cost) return BAD('Not enough money', cost);
  return OK(cost);
}

export function checkRemovePath(park: ParkState, tiles: Tile[], fixed: Set<string>): Check {
  const removable = tiles.filter(([x, y]) => inBounds(park, x, y) && park.paths[y * park.w + x] > 0);
  if (removable.length === 0) return BAD('Nothing to remove');
  if (removable.some(([x, y]) => fixed.has(`${x},${y}`))) return BAD('The entrance path cannot be removed');
  return OK(0);
}
