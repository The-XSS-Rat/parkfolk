import { Container, Sprite, type Texture } from 'pixi.js';
import type { ParkState, Replay } from '../api';
import { tileCenter } from '../iso';
import type { Art } from './assets';

// Replay guests: real sampled trajectories plus "filler" guests wandering where the crowd heat says
// people were, so busy areas look busy.

type Dir = 'ne' | 'nw' | 'se' | 'sw';

const MAX_FILLERS = 450;
const FILLER_COLORS = [0xe85d5d, 0x4d9de0, 0xf5b942, 0x6fbf73, 0xb57cf2, 0xf48fb1, 0x3fc1c9, 0xff8c42];

/** Walking direction for a step of (dx, dy) in tile space. */
export function dirFor(dx: number, dy: number): Dir {
  if (Math.abs(dx) >= Math.abs(dy)) return dx >= 0 ? 'se' : 'nw';
  return dy >= 0 ? 'sw' : 'ne';
}

/**
 * One guest: the body frame plus, when the atlas has it, a white shirt mask drawn on top and tinted
 * with the guest's colour. Without a shirt mask the whole (placeholder) body is tinted instead.
 */
export class GuestSprite extends Container {
  private body: Sprite;
  private shirt: Sprite | null = null;

  constructor(
    private art: Art,
    color: number,
  ) {
    super();
    const tex = art.tex('guest/se/0');
    this.body = new Sprite(tex);
    setAnchor(this.body, tex);
    this.addChild(this.body);
    if (art.has('guestshirt/se/0')) {
      const st = art.tex('guestshirt/se/0');
      this.shirt = new Sprite(st);
      setAnchor(this.shirt, st);
      this.shirt.tint = color;
      this.addChild(this.shirt);
    } else {
      this.body.tint = color;
    }
  }

  setFrame(dir: Dir, frame: number): void {
    const t = this.art.tex(`guest/${dir}/${frame}`);
    if (this.body.texture !== t) {
      this.body.texture = t;
      setAnchor(this.body, t);
    }
    if (this.shirt) {
      const st = this.art.tex(`guestshirt/${dir}/${frame}`);
      if (this.shirt.texture !== st) {
        this.shirt.texture = st;
        setAnchor(this.shirt, st);
      }
    }
  }
}

function setAnchor(s: Sprite, t: Texture): void {
  const a = t.defaultAnchor;
  if (a && (a.x || a.y)) s.anchor.set(a.x, a.y);
  else s.anchor.set(0.5, 0.923);
}

interface Filler {
  sprite: GuestSprite;
  from: number;
  to: number;
  t: number;
  speed: number;
  dir: Dir;
  ox: number;
  oy: number;
}

function hash(i: number): number {
  let x = (i + 1) * 2654435761;
  x ^= x >>> 13;
  return ((x >>> 0) % 1000) / 1000;
}

export class GuestLayer {
  private sampled: GuestSprite[] = [];
  private sampledDir: Dir[] = [];
  private fillers: Filler[] = [];
  private replay: Replay | null = null;
  private park: ParkState | null = null;
  private crowd: number[][] | null = null;
  private hour = -1;
  private lastTick = 0;
  private rng = 1;

  constructor(
    private art: Art,
    private layer: Container,
  ) {}

  setReplay(replay: Replay | null, park: ParkState | null, crowd: number[][] | null): void {
    this.clear();
    this.replay = replay;
    this.park = park;
    this.crowd = crowd;
    if (!replay) return;
    for (let i = 0; i < replay.guests.length; i++) {
      const s = this.makeSprite(replay.guests[i].color);
      s.visible = false;
      this.sampled.push(s);
      this.sampledDir.push('se');
    }
  }

  get visibleCount(): number {
    let n = 0;
    for (const s of this.sampled) if (s.visible) n++;
    for (const f of this.fillers) if (f.sprite.visible) n++;
    return n;
  }

  /** Position everyone for a fractional tick (0..720). */
  update(tick: number): void {
    const r = this.replay;
    const park = this.park;
    if (!r || !park) return;
    const W = park.w;
    const animFrame = Math.floor(performance.now() / 130);
    let sampledVisible = 0;
    for (let i = 0; i < r.guests.length; i++) {
      const g = r.guests[i];
      const s = this.sampled[i];
      const rel = tick - g.start;
      if (rel < 0 || rel >= g.path.length || g.path.length === 0) {
        s.visible = false;
        continue;
      }
      const k = Math.floor(rel);
      const a = g.path[k];
      // -1 = inside a ride or shop this minute: hidden, and never tweened to/from.
      if (a < 0) {
        s.visible = false;
        continue;
      }
      sampledVisible++;
      const next = g.path[Math.min(k + 1, g.path.length - 1)];
      const b = next < 0 ? a : next;
      const f = rel - k;
      const ax = a % W, ay = Math.floor(a / W);
      const bx = b % W, by = Math.floor(b / W);
      const fx = ax + (bx - ax) * f;
      const fy = ay + (by - ay) * f;
      const moving = a !== b;
      if (moving) this.sampledDir[i] = dirFor(bx - ax, by - ay);
      this.place(s, fx, fy, (hash(i) - 0.5) * 0.5, (hash(i + 7) - 0.5) * 0.5);
      s.setFrame(this.sampledDir[i], moving ? (animFrame + i) % 4 : 0);
      s.visible = true;
    }
    this.updateFillers(tick, sampledVisible, animFrame);
    this.lastTick = tick;
  }

  clear(): void {
    for (const s of this.sampled) s.destroy({ children: true });
    for (const f of this.fillers) f.sprite.destroy({ children: true });
    this.sampled = [];
    this.sampledDir = [];
    this.fillers = [];
    this.hour = -1;
  }

  private place(s: Container, fx: number, fy: number, jx: number, jy: number): void {
    const p = tileCenter(fx + jx * 0.6, fy + jy * 0.6);
    s.position.set(p.x, p.y);
    s.zIndex = (fx + fy + 1) * 1024 + fx + 0.5;
  }

  private makeSprite(color: number): GuestSprite {
    const s = new GuestSprite(this.art, color);
    this.layer.addChild(s);
    return s;
  }

  private random(): number {
    // xorshift, deterministic per replay
    let x = this.rng;
    x ^= x << 13;
    x ^= x >>> 17;
    x ^= x << 5;
    this.rng = x >>> 0 || 1;
    return this.rng / 4294967296;
  }

  private walkable(i: number): boolean {
    return !!this.park && this.park.paths[i] > 0;
  }

  private neighbours(i: number): number[] {
    const park = this.park!;
    const W = park.w;
    const x = i % W;
    const y = Math.floor(i / W);
    const out: number[] = [];
    if (y > 0 && this.walkable(i - W)) out.push(i - W);
    if (x < W - 1 && this.walkable(i + 1)) out.push(i + 1);
    if (y < park.h - 1 && this.walkable(i + W)) out.push(i + W);
    if (x > 0 && this.walkable(i - 1)) out.push(i - 1);
    return out;
  }

  private pickNext(f: Filler, heat: number[] | undefined): number {
    const n = this.neighbours(f.to).filter((j) => j !== f.from);
    const options = n.length ? n : this.neighbours(f.to);
    if (!options.length) return f.to;
    let total = 0;
    const w = options.map((j) => (total += 0.3 + (heat?.[j] ?? 0)));
    const r = this.random() * total;
    return options[w.findIndex((c) => c >= r)] ?? options[0];
  }

  private spawnTiles(heat: number[]): { tiles: number[]; cum: number[]; total: number } {
    const tiles: number[] = [];
    const cum: number[] = [];
    let total = 0;
    for (let i = 0; i < heat.length; i++) {
      if (heat[i] > 0 && this.walkable(i)) {
        total += heat[i];
        tiles.push(i);
        cum.push(total);
      }
    }
    return { tiles, cum, total };
  }

  private updateFillers(tick: number, sampledVisible: number, animFrame: number): void {
    const park = this.park!;
    const crowd = this.crowd;
    const hour = Math.max(0, Math.min(11, Math.floor(tick / 60)));
    const heat = crowd?.[hour];
    const jumped = Math.abs(tick - this.lastTick) > 30;
    if (hour !== this.hour || jumped) {
      this.hour = hour;
      const spawn = heat ? this.spawnTiles(heat) : { tiles: [], cum: [], total: 0 };
      const target = Math.max(0, Math.min(MAX_FILLERS, Math.round(spawn.total) - sampledVisible));
      if (jumped || this.fillers.length) {
        for (const f of this.fillers) f.sprite.destroy({ children: true });
        this.fillers = [];
      }
      while (this.fillers.length > target) this.fillers.pop()!.sprite.destroy({ children: true });
      while (this.fillers.length < target && spawn.tiles.length) {
        const r = this.random() * spawn.total;
        let lo = 0;
        let hi = spawn.cum.length - 1;
        while (lo < hi) {
          const mid = (lo + hi) >> 1;
          if (spawn.cum[mid] < r) lo = mid + 1;
          else hi = mid;
        }
        const tile = spawn.tiles[lo];
        const color = FILLER_COLORS[Math.floor(this.random() * FILLER_COLORS.length)];
        const f: Filler = {
          sprite: this.makeSprite(color),
          from: tile,
          to: tile,
          t: this.random(),
          speed: 0.6 + this.random() * 0.6,
          dir: 'se',
          ox: this.random() - 0.5,
          oy: this.random() - 0.5,
        };
        f.to = this.pickNext(f, heat);
        this.fillers.push(f);
      }
    }
    const dt = Math.max(0, Math.min(5, tick - this.lastTick));
    const W = park.w;
    for (let k = 0; k < this.fillers.length; k++) {
      const f = this.fillers[k];
      f.t += dt * f.speed;
      while (f.t >= 1) {
        f.t -= 1;
        const next = this.pickNext(f, heat);
        f.from = f.to;
        f.to = next;
      }
      const ax = f.from % W, ay = Math.floor(f.from / W);
      const bx = f.to % W, by = Math.floor(f.to / W);
      if (f.from !== f.to) f.dir = dirFor(bx - ax, by - ay);
      this.place(f.sprite, ax + (bx - ax) * f.t, ay + (by - ay) * f.t, f.ox, f.oy);
      f.sprite.setFrame(f.dir, f.from !== f.to ? (animFrame + k) % 4 : 0);
      f.sprite.visible = true;
    }
  }
}
