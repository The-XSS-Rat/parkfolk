import { Application, Container, Sprite } from 'pixi.js';
import type { CatalogItem, ParkState } from '../api';
import { pathMask } from '../game/paths';
import { depthOf, footprintAnchor, iso, tileCenter, worldToTile, type Point } from '../iso';
import { Art, defaultSize } from './assets';
import { Camera } from './camera';
import { GuestLayer } from './guests';
import { HeatLayer } from './heat';
import { ObjectLayer, anchorSprite } from './objects';

// The isometric park view: terrain, paths, heat overlay, cursors, depth-sorted objects and guests.

export type PointerKind = 'down' | 'move' | 'up' | 'leave';
export type PointerHandler = (kind: PointerKind, tile: Point | null, e: PointerEvent) => void;

export class World {
  readonly app = new Application();
  art!: Art;
  camera!: Camera;
  objects!: ObjectLayer;
  guests!: GuestLayer;
  heat!: HeatLayer;
  private root = new Container({ label: 'world' });
  private terrainLayer = new Container({ label: 'terrain' });
  private pathLayer = new Container({ label: 'paths' });
  private overlayLayer = new Container({ label: 'overlay' });
  private cursorLayer = new Container({ label: 'cursor' });
  private entityLayer = new Container({ label: 'entities', sortableChildren: true });
  private terrainSprites: Sprite[] = [];
  private terrainSig = '';
  private pathSprites = new Map<number, Sprite>();
  private cursorSprites: Sprite[] = [];
  private ghost: Sprite | null = null;
  private ghostKey = '';
  private onPointer: PointerHandler | null = null;
  private lastRender = 0;
  private disposers: (() => void)[] = [];
  park: ParkState | null = null;

  static async create(host: HTMLElement, itemOf: (key: string) => CatalogItem | undefined): Promise<World> {
    const w = new World();
    await w.init(host, itemOf);
    return w;
  }

  private async init(host: HTMLElement, itemOf: (key: string) => CatalogItem | undefined): Promise<void> {
    await this.app.init({
      resizeTo: host,
      backgroundAlpha: 0,
      antialias: true,
      autoDensity: true,
      resolution: Math.min(2, window.devicePixelRatio || 1),
      preference: 'webgl',
    });
    const canvas = this.app.canvas;
    canvas.setAttribute('data-testid', 'world-canvas');
    canvas.classList.add('world-canvas');
    host.append(canvas);

    this.art = new Art(this.app.renderer, (kind, key) => {
      const it = itemOf(key);
      return it ? { w: it.w, h: it.h } : defaultSize(kind, key);
    });
    await this.art.load();

    this.root.addChild(this.terrainLayer, this.pathLayer, this.overlayLayer, this.cursorLayer, this.entityLayer);
    this.app.stage.addChild(this.root);
    this.objects = new ObjectLayer(this.art, this.entityLayer);
    this.guests = new GuestLayer(this.art, this.entityLayer);
    this.heat = new HeatLayer(this.overlayLayer);

    this.camera = new Camera(this.root, canvas, () => this.app.screen);
    this.app.ticker.add((t) => {
      this.camera.update(t.deltaMS / 1000);
      this.lastRender = performance.now();
    });

    const local = (e: PointerEvent) => {
      const r = canvas.getBoundingClientRect();
      return { x: e.clientX - r.left, y: e.clientY - r.top };
    };
    const forward = (kind: PointerKind) => (e: PointerEvent) => {
      if (!this.onPointer) return;
      if (kind !== 'leave' && kind !== 'up' && e.target !== canvas) return;
      if (this.camera.dragging && kind !== 'up') return;
      const l = local(e);
      const w = this.camera.toWorld(l.x, l.y);
      const t = worldToTile(w.x, w.y);
      const inside = this.park && t.x >= 0 && t.y >= 0 && t.x < this.park.w && t.y < this.park.h;
      this.onPointer(kind, inside ? t : null, e);
    };
    const add = (t: EventTarget, type: string, fn: EventListener) => {
      t.addEventListener(type, fn);
      this.disposers.push(() => t.removeEventListener(type, fn));
    };
    add(canvas, 'pointerdown', forward('down') as EventListener);
    add(window, 'pointermove', forward('move') as EventListener);
    add(window, 'pointerup', forward('up') as EventListener);
    add(canvas, 'pointerleave', forward('leave') as EventListener);
  }

  setPointerHandler(fn: PointerHandler | null): void {
    this.onPointer = fn;
  }

  /** Time of the last rendered frame (performance.now()). */
  get lastFrameAt(): number {
    return this.lastRender;
  }

  setPark(park: ParkState, itemOf: (key: string) => CatalogItem | undefined, entrance: [number, number]): void {
    const first = !this.park || this.park.w !== park.w || this.park.h !== park.h || this.park.park_id !== park.park_id;
    this.park = park;
    this.syncTerrain(park);
    this.syncPaths(park);
    this.objects.sync(park, itemOf, entrance);
    if (first) {
      const top = iso(0, 0);
      const bottom = iso(park.w, park.h);
      const left = iso(0, park.h);
      const right = iso(park.w, 0);
      this.camera.setBounds(left.x - 100, right.x + 100, top.y - 100, bottom.y + 100);
      // start looking at the entrance, a little into the park
      const c = tileCenter(entrance[0], entrance[1] - 8);
      this.camera.centerOn(c.x, c.y);
    }
  }

  private syncTerrain(park: ParkState): void {
    const sig = `${park.w}x${park.h}:${(park.terrain ?? []).join('')}`;
    if (sig === this.terrainSig) return;
    this.terrainSig = sig;
    for (const s of this.terrainSprites) s.destroy();
    this.terrainSprites = [];
    for (let y = 0; y < park.h; y++) {
      for (let x = 0; x < park.w; x++) {
        const water = (park.terrain?.[y * park.w + x] ?? 0) === 1;
        const variant = (x * 7 + y * 13 + ((x * y) % 5)) % 4;
        const tex = this.art.tex(water ? 'terrain/water/0' : `terrain/grass/${variant}`);
        const s = new Sprite(tex);
        anchorSprite(s, tex);
        const p = footprintAnchor(x, y, 1, 1);
        s.position.set(p.x, p.y);
        this.terrainLayer.addChild(s);
        this.terrainSprites.push(s);
      }
    }
  }

  private syncPaths(park: ParkState): void {
    const seen = new Set<number>();
    for (let i = 0; i < park.paths.length; i++) {
      const kind = park.paths[i];
      if (!kind) continue;
      seen.add(i);
      const x = i % park.w;
      const y = Math.floor(i / park.w);
      const key = `path/${kind === 2 ? 'queue' : 'path'}/${pathMask(park.paths, park.w, park.h, x, y)}`;
      const tex = this.art.tex(key);
      let s = this.pathSprites.get(i);
      if (!s) {
        s = new Sprite(tex);
        const p = footprintAnchor(x, y, 1, 1);
        s.position.set(p.x, p.y);
        this.pathSprites.set(i, s);
      } else if (s.texture !== tex) {
        s.texture = tex;
      }
      // Flat paths lie on the ground layer; queue posts stick up, so they depth-sort with objects.
      const layer = kind === 2 ? this.entityLayer : this.pathLayer;
      if (s.parent !== layer) layer.addChild(s);
      s.zIndex = kind === 2 ? depthOf(x, y) - 0.25 : 0;
      anchorSprite(s, tex);
    }
    for (const [i, s] of this.pathSprites) {
      if (!seen.has(i)) {
        s.destroy();
        this.pathSprites.delete(i);
      }
    }
  }

  /** Show cursor diamonds over tiles. */
  setCursor(tiles: Point[], ok: boolean): void {
    const tex = this.art.tex(ok ? 'ui/cursor_ok/0' : 'ui/cursor_bad/0');
    while (this.cursorSprites.length < tiles.length) {
      const s = new Sprite(tex);
      this.cursorLayer.addChild(s);
      this.cursorSprites.push(s);
    }
    this.cursorSprites.forEach((s, k) => {
      const t = tiles[k];
      if (!t) {
        s.visible = false;
        return;
      }
      s.texture = tex;
      anchorSprite(s, tex);
      const p = footprintAnchor(t.x, t.y, 1, 1);
      s.position.set(p.x, p.y);
      s.alpha = 1;
      s.visible = true;
    });
  }

  /** Mark an entrance tile with a fainter cursor. */
  setCursorExtra(tile: Point | null, ok: boolean): void {
    if (!tile) return;
    const tex = this.art.tex(ok ? 'ui/cursor_ok/0' : 'ui/cursor_bad/0');
    const s = new Sprite(tex);
    anchorSprite(s, tex);
    const p = footprintAnchor(tile.x, tile.y, 1, 1);
    s.position.set(p.x, p.y);
    s.alpha = 0.45;
    this.cursorLayer.addChild(s);
    this.cursorSprites.push(s);
  }

  clearCursor(): void {
    for (const s of this.cursorSprites) s.destroy();
    this.cursorSprites = [];
    this.setGhost(null);
  }

  /** Semi-transparent preview of an object about to be placed. */
  setGhost(item: CatalogItem | null, x = 0, y = 0, ok = true): void {
    if (!item) {
      this.ghost?.destroy();
      this.ghost = null;
      this.ghostKey = '';
      return;
    }
    const key = `${item.kind}/${item.key}/0`;
    if (this.ghostKey !== key) {
      this.ghost?.destroy();
      const tex = this.art.tex(key);
      this.ghost = new Sprite(tex);
      anchorSprite(this.ghost, tex, item.w, item.h);
      this.entityLayer.addChild(this.ghost);
      this.ghostKey = key;
    }
    const g = this.ghost!;
    const p = footprintAnchor(x, y, item.w, item.h);
    g.position.set(p.x, p.y);
    g.zIndex = depthOf(x, y, item.w, item.h) + 0.5;
    g.alpha = ok ? 0.75 : 0.45;
    g.tint = ok ? 0xffffff : 0xff8080;
  }

  /** Tile (x, y) centre → viewport (client) px. */
  tileToPage(x: number, y: number): Point {
    const c = tileCenter(x, y);
    const l = this.camera.toLocal(c.x, c.y);
    const r = this.app.canvas.getBoundingClientRect();
    return { x: l.x + r.left + window.scrollX, y: l.y + r.top + window.scrollY };
  }

  /** Viewport (client) px → tile (may be out of the map). */
  pageToTile(px: number, py: number): Point {
    const r = this.app.canvas.getBoundingClientRect();
    const w = this.camera.toWorld(px - window.scrollX - r.left, py - window.scrollY - r.top);
    return worldToTile(w.x, w.y);
  }

  destroy(): void {
    this.disposers.forEach((d) => d());
    this.camera?.destroy();
    this.guests?.clear();
    this.app.destroy(true, { children: true });
  }
}
