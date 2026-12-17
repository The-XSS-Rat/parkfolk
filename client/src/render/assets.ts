import { Assets, Texture, type Renderer, type Spritesheet } from 'pixi.js';
import { drawPlaceholder } from './placeholder';

// Loads the sprite atlas listed in /assets/manifest.json. Any frame the atlas lacks (or every frame,
// if loading fails) is generated at runtime with Pixi Graphics, so the game always renders.

export type SizeOf = (kind: string, key: string) => { w: number; h: number };

/** Footprints from the plan's catalog, used when the catalog has not loaded yet. */
const DEFAULT_SIZES: Record<string, [number, number]> = {
  carousel: [3, 3],
  spin_cups: [3, 3],
  sky_wheel: [4, 4],
  drop_tower: [2, 2],
  log_splash: [6, 4],
  timber_twister: [8, 6],
  ghost_manor: [4, 4],
};

export function defaultSize(kind: string, key: string): { w: number; h: number } {
  const s = kind === 'ride' ? DEFAULT_SIZES[key] : undefined;
  return s ? { w: s[0], h: s[1] } : { w: 1, h: 1 };
}

/** Collect every *.json path mentioned anywhere in a manifest, whatever its shape. */
export function sheetUrlsFromManifest(manifest: unknown, base: string): string[] {
  const out: string[] = [];
  const visit = (v: unknown) => {
    if (typeof v === 'string') {
      if (v.endsWith('.json') && !v.endsWith('manifest.json')) out.push(v);
    } else if (Array.isArray(v)) v.forEach(visit);
    else if (v && typeof v === 'object') Object.values(v).forEach(visit);
  };
  visit(manifest);
  return [...new Set(out)].map((u) => (/^(https?:)?\//.test(u) ? u : base + u));
}

export class Art {
  private atlas = new Map<string, Texture>();
  private animations = new Map<string, Texture[]>();
  private generated = new Map<string, Texture>();
  atlasLoaded = false;

  constructor(
    private renderer: Renderer,
    private sizeOf: SizeOf = defaultSize,
  ) {}

  setSizeOf(fn: SizeOf): void {
    this.sizeOf = fn;
  }

  async load(base = '/assets/'): Promise<void> {
    try {
      const res = await fetch(base + 'manifest.json', { cache: 'no-cache' });
      if (!res.ok) throw new Error(`manifest ${res.status}`);
      const ctype = res.headers.get('content-type') ?? '';
      if (!ctype.includes('json')) throw new Error('manifest is not JSON');
      const urls = sheetUrlsFromManifest(await res.json(), base);
      for (const url of urls) {
        const sheet = await Assets.load<Spritesheet>(url);
        if (!sheet?.textures) continue;
        for (const [k, t] of Object.entries(sheet.textures)) this.atlas.set(k, t);
        for (const [k, a] of Object.entries(sheet.animations ?? {})) this.animations.set(k, a);
      }
      this.atlasLoaded = this.atlas.size > 0;
    } catch (e) {
      console.info('[parkfolk] art atlas unavailable, using generated placeholders:', (e as Error).message);
    }
  }

  has(key: string): boolean {
    return this.atlas.has(key);
  }

  /** Texture for a frame key, generated on demand when the atlas lacks it. */
  tex(key: string): Texture {
    const t = this.atlas.get(key) ?? this.generated.get(key);
    if (t) return t;
    return this.generate(key);
  }

  /** Animation frames for a ride. */
  rideFrames(key: string): Texture[] {
    const anim = this.animations.get(`ride/${key}`);
    if (anim?.length) return anim;
    const frames: Texture[] = [];
    for (let i = 0; i < 4; i++) {
      const k = `ride/${key}/${i}`;
      if (i > 0 && !this.atlas.has(k) && this.atlas.has(`ride/${key}/0`)) break;
      frames.push(this.tex(k));
    }
    return frames;
  }

  private generate(key: string): Texture {
    const [kind, name] = key.split('/');
    const size = kind === 'ride' || kind === 'shop' || kind === 'scenery' ? this.sizeOf(kind, name) : { w: 1, h: 1 };
    const g = drawPlaceholder(key, size.w, size.h);
    const b = g.getLocalBounds();
    const tex = this.renderer.generateTexture({
      target: g,
      resolution: 2,
      antialias: true,
      defaultAnchor: { x: b.width ? -b.x / b.width : 0.5, y: b.height ? -b.y / b.height : 1 },
    });
    g.destroy();
    this.generated.set(key, tex);
    return tex;
  }
}

export const WHITE = Texture.WHITE;
