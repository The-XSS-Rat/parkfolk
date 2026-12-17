import { Graphics, type Container } from 'pixi.js';
import type { MonthResult, ParkState } from '../api';
import type { HeatMode } from '../game/state';
import { iso } from '../iso';

// Heat-map overlays (crowd by hour, litter, mood) drawn as tinted tile diamonds.

function lerp(a: number, b: number, t: number): number {
  const r = ((a >> 16) & 255) + ((((b >> 16) & 255) - ((a >> 16) & 255)) * t);
  const g = ((a >> 8) & 255) + ((((b >> 8) & 255) - ((a >> 8) & 255)) * t);
  const bl = (a & 255) + (((b & 255) - (a & 255)) * t);
  return (Math.round(r) << 16) | (Math.round(g) << 8) | Math.round(bl);
}

/** Colour ramp for a normalised value 0..1. */
export function heatColor(mode: HeatMode, v: number): number {
  const t = Math.max(0, Math.min(1, v));
  if (mode === 'mood') return t < 0.5 ? lerp(0xe5484d, 0xf5c842, t * 2) : lerp(0xf5c842, 0x3cc46a, (t - 0.5) * 2);
  if (mode === 'litter') return lerp(0xd9b26f, 0x7a3e12, t);
  return t < 0.5 ? lerp(0x7fd1ff, 0xffd23f, t * 2) : lerp(0xffd23f, 0xff3b3b, (t - 0.5) * 2);
}

export class HeatLayer {
  private g = new Graphics();

  constructor(layer: Container) {
    this.g.label = 'heat';
    layer.addChild(this.g);
  }

  draw(park: ParkState | null, result: MonthResult | null, mode: HeatMode, hour: number): void {
    this.g.clear();
    if (!park || !result || mode === 'off') return;
    const W = park.w;
    let values: number[] | undefined;
    if (mode === 'crowd') values = result.heat.crowd[Math.max(0, Math.min(result.heat.crowd.length - 1, hour))];
    else if (mode === 'litter') values = result.heat.litter;
    else values = result.heat.mood;
    if (!values) return;
    let max = 0;
    for (const v of values) if (v > max) max = v;
    if (mode === 'mood') max = 1;
    if (max <= 0) return;
    for (let i = 0; i < values.length; i++) {
      const v = values[i];
      const walk = park.paths[i] > 0;
      if (mode === 'mood' ? !walk && v <= 0 : v <= 0) continue;
      const n = v / max;
      const x = i % W;
      const y = Math.floor(i / W);
      const t = iso(x, y);
      const r = iso(x + 1, y);
      const b = iso(x + 1, y + 1);
      const l = iso(x, y + 1);
      const alpha = mode === 'mood' ? 0.55 : 0.25 + 0.5 * Math.sqrt(n);
      this.g.poly([t.x, t.y, r.x, r.y, b.x, b.y, l.x, l.y]).fill({ color: heatColor(mode, n), alpha });
    }
  }
}
