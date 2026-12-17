import type { Tile } from '../api';
import type { Point } from '../iso';
import type { PointerKind, World } from '../render/world';
import { money } from '../ui/dom';
import { run } from './commands';
import { straightLine } from './paths';
import { checkBuildPath, checkPlace, checkRemovePath, fixedPathTiles, inBounds, occupancy } from './rules';
import { canEdit, item, on, set, state, type Tool } from './state';

// Mouse tools on the world: select, path/queue (drag a straight line), bulldoze, place.

export type HintFn = (text: string, ok: boolean, at: { x: number; y: number } | null) => void;

export function setTool(tool: Tool): void {
  set('tool', tool);
  if (tool.kind !== 'select') set('selected', null);
}

export class ToolController {
  private dragStart: Point | null = null;
  private hover: Point | null = null;
  private lastClient = { x: 0, y: 0 };
  private disposers: (() => void)[] = [];

  constructor(
    private world: World,
    private hint: HintFn,
  ) {
    world.setPointerHandler((kind, tile, e) => this.onPointer(kind, tile, e));
    const key = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        this.dragStart = null;
        setTool({ kind: 'select' });
        set('selected', null);
      }
    };
    window.addEventListener('keydown', key);
    this.disposers.push(() => window.removeEventListener('keydown', key));
    this.disposers.push(on('tool', () => this.refresh()));
    this.disposers.push(on('park', () => this.refresh()));
    this.disposers.push(on('rival', () => this.refresh()));
    this.disposers.push(on('replay', () => this.refresh()));
  }

  destroy(): void {
    this.world.setPointerHandler(null);
    this.disposers.forEach((d) => d());
  }

  private refresh(): void {
    if (!this.hover) {
      this.world.clearCursor();
      this.hint('', true, null);
      return;
    }
    this.preview(this.hover);
  }

  private onPointer(kind: PointerKind, tile: Point | null, e: PointerEvent): void {
    this.lastClient = { x: e.clientX, y: e.clientY };
    if (kind === 'leave') {
      if (!this.dragStart) {
        this.hover = null;
        this.refresh();
      }
      return;
    }
    if (kind === 'move') {
      if (tile) this.hover = tile;
      else if (!this.dragStart) this.hover = null;
      this.refresh();
      return;
    }
    if (kind === 'down') {
      if (e.button !== 0 || !tile) return;
      this.hover = tile;
      const t = state.tool;
      if (t.kind === 'path' || t.kind === 'bulldoze') {
        if (!canEdit()) return;
        this.dragStart = tile;
        this.refresh();
      } else if (t.kind === 'place') {
        void this.place(tile);
      } else {
        this.select(tile);
      }
      return;
    }
    if (kind === 'up' && this.dragStart && e.button === 0) {
      const start = this.dragStart;
      const end = tile ?? this.hover ?? start;
      this.dragStart = null;
      void this.commitLine(start, end);
    }
  }

  private lineTiles(end: Point): Tile[] {
    const start = this.dragStart ?? end;
    return straightLine(start.x, start.y, end.x, end.y);
  }

  private preview(at: Point): void {
    const park = state.park;
    const t = state.tool;
    const w = this.world;
    w.clearCursor();
    if (!park || state.rival || state.replayActive || t.kind === 'select') {
      this.hint('', true, null);
      if (park && t.kind === 'select' && !state.replayActive) {
        const occ = occupancy(state.rival?.park ?? park, item);
        const o = occ.get(at.y * park.w + at.x);
        if (o) {
          const it = item(o.key);
          w.setCursor(this.footprint(o.x, o.y, it?.w ?? 1, it?.h ?? 1), true);
        }
      }
      return;
    }
    const occ = occupancy(park, item);
    const editable = canEdit();
    if (t.kind === 'path') {
      const tiles = this.lineTiles(at);
      const c = checkBuildPath(park, tiles, t.path, state.catalog, occ);
      const ok = c.ok && editable;
      w.setCursor(tiles.map(([x, y]) => ({ x, y })), ok);
      this.hint(editable ? (c.ok ? `${t.path === 'queue' ? 'Queue' : 'Path'} ${money(c.cost)}` : c.reason) : 'Not editable now', ok, this.lastClient);
      return;
    }
    if (t.kind === 'bulldoze') {
      if (!this.dragStart) {
        const o = occ.get(at.y * park.w + at.x);
        if (o) {
          const it = item(o.key);
          w.setCursor(this.footprint(o.x, o.y, it?.w ?? 1, it?.h ?? 1), editable);
          this.hint(`Remove ${it?.name ?? o.key}`, editable, this.lastClient);
          return;
        }
      }
      const tiles = this.lineTiles(at);
      const c = checkRemovePath(park, tiles, fixedPathTiles(state.catalog));
      w.setCursor(tiles.map(([x, y]) => ({ x, y })), c.ok && editable);
      this.hint(c.ok ? 'Remove path' : c.reason, c.ok && editable, this.lastClient);
      return;
    }
    const it = item(t.key);
    if (!it) return;
    const c = checkPlace(park, it, at.x, at.y, occ);
    const ok = c.ok && editable;
    w.setCursor(this.footprint(at.x, at.y, it.w, it.h), ok);
    if (it.entrance) {
      const ex = at.x + it.entrance[0];
      const ey = at.y + it.entrance[1];
      if (inBounds(park, ex, ey)) w.setCursorExtra({ x: ex, y: ey }, park.paths[ey * park.w + ex] > 0);
    }
    w.setGhost(it, at.x, at.y, ok);
    this.hint(editable ? (c.ok ? `${it.name} ${money(it.cost)}` : c.reason) : 'Not editable now', ok, this.lastClient);
  }

  private footprint(x: number, y: number, w: number, h: number): Point[] {
    const out: Point[] = [];
    for (let dy = 0; dy < h; dy++) for (let dx = 0; dx < w; dx++) out.push({ x: x + dx, y: y + dy });
    return out;
  }

  private select(tile: Point): void {
    const park = state.rival?.park ?? state.park;
    if (!park || state.replayActive) return;
    const o = occupancy(park, item).get(tile.y * park.w + tile.x);
    const it = o ? item(o.key) : undefined;
    set('selected', o && it && it.kind !== 'scenery' ? o.id : null);
  }

  private async place(tile: Point): Promise<void> {
    const t = state.tool;
    const park = state.park;
    if (t.kind !== 'place' || !park || !canEdit()) return;
    const it = item(t.key);
    if (!it) return;
    const c = checkPlace(park, it, tile.x, tile.y, occupancy(park, item));
    if (!c.ok) {
      this.hint(c.reason, false, this.lastClient);
      return;
    }
    await run({ type: 'place', key: it.key, x: tile.x, y: tile.y }).catch(() => undefined);
  }

  private async commitLine(start: Point, end: Point): Promise<void> {
    const t = state.tool;
    const park = state.park;
    if (!park || !canEdit()) return;
    const tiles: Tile[] = straightLine(start.x, start.y, end.x, end.y);
    if (t.kind === 'path') {
      const c = checkBuildPath(park, tiles, t.path, state.catalog, occupancy(park, item));
      if (!c.ok) return;
      await run({ type: 'build_path', tiles: tiles.filter(([x, y]) => park.paths[y * park.w + x] !== (t.path === 'queue' ? 2 : 1)), kind: t.path }).catch(() => undefined);
    } else if (t.kind === 'bulldoze') {
      const occ = occupancy(park, item);
      if (start.x === end.x && start.y === end.y) {
        const o = occ.get(start.y * park.w + start.x);
        if (o) {
          await run({ type: 'remove', id: o.id }).catch(() => undefined);
          return;
        }
      }
      const c = checkRemovePath(park, tiles, fixedPathTiles(state.catalog));
      if (!c.ok) return;
      await run({ type: 'remove_path', tiles: tiles.filter(([x, y]) => park.paths[y * park.w + x] > 0) }).catch(() => undefined);
    }
  }
}
