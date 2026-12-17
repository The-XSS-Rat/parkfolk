import { Sprite } from 'pixi.js';
import type { World } from './world';

// Sprite thumbnails (data URLs) for the DOM build palette.

const cache = new Map<string, Promise<string>>();

export function thumbnail(world: World, frameKey: string): Promise<string> {
  let p = cache.get(frameKey);
  if (!p) {
    p = (async () => {
      const s = new Sprite(world.art.tex(frameKey));
      try {
        return await world.app.renderer.extract.base64({ target: s, format: 'png' });
      } finally {
        s.destroy();
      }
    })().catch(() => '');
    cache.set(frameKey, p);
  }
  return p;
}

export function clearThumbnails(): void {
  cache.clear();
}
