import { AnimatedSprite, Sprite, type Container, type Texture } from 'pixi.js';
import type { CatalogItem, ParkState } from '../api';
import { depthOf, footprintAnchor, footprintSpriteAnchor } from '../iso';
import type { Art } from './assets';

// Placed objects (rides, shops, scenery) plus the entrance gate, depth-sorted in the entities layer.

export function anchorSprite(s: Sprite, tex: Texture, w = 1, h = 1): void {
  const a = tex.defaultAnchor ?? footprintSpriteAnchor(w, h);
  s.anchor.set(a.x, a.y);
}

export function frameKey(item: Pick<CatalogItem, 'kind' | 'key'>, frame = 0): string {
  return `${item.kind}/${item.key}/${frame}`;
}

interface Entry {
  key: string;
  x: number;
  y: number;
  sprite: Sprite;
}

export class ObjectLayer {
  private entries = new Map<string, Entry>();
  private gate: Sprite | null = null;
  private selected: string | null = null;
  private animate = true;

  constructor(
    private art: Art,
    private layer: Container,
  ) {}

  sync(park: ParkState, itemOf: (key: string) => CatalogItem | undefined, entrance: [number, number]): void {
    const seen = new Set<string>();
    for (const o of park.objects) {
      seen.add(o.id);
      const it = itemOf(o.key);
      const kind = it?.kind ?? guessKind(o.key);
      const w = it?.w ?? 1;
      const h = it?.h ?? 1;
      let e = this.entries.get(o.id);
      if (e && (e.key !== o.key || e.x !== o.x || e.y !== o.y)) {
        e.sprite.destroy();
        this.entries.delete(o.id);
        e = undefined;
      }
      if (!e) {
        const sprite = this.makeSprite(kind, o.key, w, h);
        const p = footprintAnchor(o.x, o.y, w, h);
        sprite.position.set(p.x, p.y);
        sprite.zIndex = depthOf(o.x, o.y, w, h);
        sprite.label = `object:${o.id}`;
        this.layer.addChild(sprite);
        e = { key: o.key, x: o.x, y: o.y, sprite };
        this.entries.set(o.id, e);
      }
      e.sprite.tint = this.selected === o.id ? 0xfff0a0 : 0xffffff;
    }
    for (const [id, e] of this.entries) {
      if (!seen.has(id)) {
        e.sprite.destroy();
        this.entries.delete(id);
      }
    }
    if (!this.gate) {
      const tex = this.art.tex('ui/entrance/0');
      this.gate = new Sprite(tex);
      anchorSprite(this.gate, tex);
      this.gate.label = 'entrance';
      this.layer.addChild(this.gate);
    }
    const [ex, ey] = entrance;
    const gp = footprintAnchor(ex, ey, 1, 1);
    this.gate.position.set(gp.x, gp.y);
    this.gate.zIndex = depthOf(ex, ey) + 1;
  }

  select(id: string | null): void {
    this.selected = id;
    for (const [oid, e] of this.entries) e.sprite.tint = oid === id ? 0xfff0a0 : 0xffffff;
  }

  setAnimating(on: boolean): void {
    this.animate = on;
    for (const e of this.entries.values()) {
      if (e.sprite instanceof AnimatedSprite) {
        if (on) e.sprite.play();
        else e.sprite.stop();
      }
    }
  }

  clear(): void {
    for (const e of this.entries.values()) e.sprite.destroy();
    this.entries.clear();
    this.gate?.destroy();
    this.gate = null;
  }

  private makeSprite(kind: string, key: string, w: number, h: number): Sprite {
    if (kind === 'ride') {
      const frames = this.art.rideFrames(key);
      if (frames.length > 1) {
        const a = new AnimatedSprite({ textures: frames, updateAnchor: true });
        anchorSprite(a, frames[0], w, h);
        a.animationSpeed = 0.08;
        if (this.animate) a.play();
        return a;
      }
    }
    const tex = this.art.tex(`${kind}/${key}/0`);
    const s = new Sprite(tex);
    anchorSprite(s, tex, w, h);
    return s;
  }
}

function guessKind(key: string): string {
  return key.endsWith('_stall') || key === 'ice_cream' || key === 'souvenir' || key === 'toilets' || key === 'info_kiosk'
    ? 'shop'
    : 'scenery';
}
