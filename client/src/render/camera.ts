import type { Container } from 'pixi.js';
import type { Point } from '../iso';

// Camera: pan with right/middle drag or WASD/arrows, zoom with the wheel around the pointer.

const MIN_ZOOM = 0.35;
const MAX_ZOOM = 2.5;
const PAN_SPEED = 900; // screen px per second

export class Camera {
  /** World point at the centre of the screen. */
  x = 0;
  y = 0;
  zoom = 1;
  private keys = new Set<string>();
  private drag: { px: number; py: number; x: number; y: number } | null = null;
  private bounds = { minX: -1400, maxX: 1400, minY: -200, maxY: 1500 };
  private disposers: (() => void)[] = [];

  constructor(
    private view: Container,
    private canvas: HTMLCanvasElement,
    private screen: () => { width: number; height: number },
  ) {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const listen = (t: EventTarget, type: string, fn: (e: any) => void, opts?: AddEventListenerOptions) => {
      t.addEventListener(type, fn as EventListener, opts);
      this.disposers.push(() => t.removeEventListener(type, fn as EventListener, opts));
    };
    listen(canvas, 'wheel', (e: WheelEvent) => this.onWheel(e), { passive: false });
    listen(canvas, 'pointerdown', (e: PointerEvent) => this.onDown(e));
    listen(window, 'pointermove', (e: PointerEvent) => this.onMove(e));
    listen(window, 'pointerup', (e: PointerEvent) => this.onUp(e));
    listen(canvas, 'contextmenu', (e: Event) => e.preventDefault());
    listen(window, 'keydown', (e: KeyboardEvent) => {
      if (isTyping(e)) return;
      const k = e.key.toLowerCase();
      if (['w', 'a', 's', 'd', 'arrowup', 'arrowdown', 'arrowleft', 'arrowright'].includes(k)) {
        this.keys.add(k);
        e.preventDefault();
      }
    });
    listen(window, 'keyup', (e: KeyboardEvent) => this.keys.delete(e.key.toLowerCase()));
    listen(window, 'blur', () => this.keys.clear());
  }

  setBounds(minX: number, maxX: number, minY: number, maxY: number): void {
    this.bounds = { minX, maxX, minY, maxY };
  }

  get dragging(): boolean {
    return this.drag !== null;
  }

  centerOn(wx: number, wy: number): void {
    this.x = wx;
    this.y = wy;
    this.apply();
  }

  /** Canvas-local CSS px → world px. */
  toWorld(lx: number, ly: number): Point {
    const s = this.screen();
    return { x: (lx - s.width / 2) / this.zoom + this.x, y: (ly - s.height / 2) / this.zoom + this.y };
  }

  /** World px → canvas-local CSS px. */
  toLocal(wx: number, wy: number): Point {
    const s = this.screen();
    return { x: (wx - this.x) * this.zoom + s.width / 2, y: (wy - this.y) * this.zoom + s.height / 2 };
  }

  zoomAt(factor: number, lx: number, ly: number): void {
    const before = this.toWorld(lx, ly);
    this.zoom = Math.min(MAX_ZOOM, Math.max(MIN_ZOOM, this.zoom * factor));
    const after = this.toWorld(lx, ly);
    this.x += before.x - after.x;
    this.y += before.y - after.y;
    this.apply();
  }

  update(dtSeconds: number): void {
    if (this.keys.size) {
      let dx = 0;
      let dy = 0;
      if (this.keys.has('a') || this.keys.has('arrowleft')) dx -= 1;
      if (this.keys.has('d') || this.keys.has('arrowright')) dx += 1;
      if (this.keys.has('w') || this.keys.has('arrowup')) dy -= 1;
      if (this.keys.has('s') || this.keys.has('arrowdown')) dy += 1;
      this.x += (dx * PAN_SPEED * dtSeconds) / this.zoom;
      this.y += (dy * PAN_SPEED * dtSeconds) / this.zoom;
    }
    this.apply();
  }

  apply(): void {
    const b = this.bounds;
    this.x = Math.min(b.maxX, Math.max(b.minX, this.x));
    this.y = Math.min(b.maxY, Math.max(b.minY, this.y));
    const s = this.screen();
    this.view.scale.set(this.zoom);
    this.view.position.set(Math.round(s.width / 2 - this.x * this.zoom), Math.round(s.height / 2 - this.y * this.zoom));
  }

  destroy(): void {
    this.disposers.forEach((d) => d());
    this.disposers = [];
  }

  private onWheel(e: WheelEvent): void {
    e.preventDefault();
    const r = this.canvas.getBoundingClientRect();
    const factor = Math.exp(-e.deltaY * 0.0015);
    this.zoomAt(factor, e.clientX - r.left, e.clientY - r.top);
  }

  private onDown(e: PointerEvent): void {
    if (e.button !== 1 && e.button !== 2) return;
    e.preventDefault();
    this.drag = { px: e.clientX, py: e.clientY, x: this.x, y: this.y };
  }

  private onMove(e: PointerEvent): void {
    if (!this.drag) return;
    this.x = this.drag.x - (e.clientX - this.drag.px) / this.zoom;
    this.y = this.drag.y - (e.clientY - this.drag.py) / this.zoom;
    this.apply();
  }

  private onUp(e: PointerEvent): void {
    if (e.button === 1 || e.button === 2) this.drag = null;
  }
}

function isTyping(e: KeyboardEvent): boolean {
  const t = e.target as HTMLElement | null;
  return !!t && (t.tagName === 'INPUT' || t.tagName === 'TEXTAREA' || t.tagName === 'SELECT' || t.isContentEditable);
}
