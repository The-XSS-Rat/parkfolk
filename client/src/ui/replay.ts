import type { Ticker } from 'pixi.js';
import { api, ApiError, type Replay } from '../api';
import { emit, set, state } from '../game/state';
import type { World } from '../render/world';
import { h } from './dom';
import { toast } from './toast';
import { weatherIcon } from './results';

// Replay of one simulated day: guests walking their sampled paths, plus crowd-based fillers.

const OPEN_HOUR = 9;
export const SPEEDS = [1, 4, 16] as const;
/** Simulation ticks (minutes) per real second at 1×. */
const BASE_TICKS_PER_SEC = 4;

export function clockLabel(tick: number): string {
  const mins = Math.max(0, Math.floor(tick));
  const hh = OPEN_HOUR + Math.floor(mins / 60);
  const mm = mins % 60;
  return `${String(Math.min(hh, 21)).padStart(2, '0')}:${String(hh >= 21 ? 0 : mm).padStart(2, '0')}`;
}

export class ReplayController {
  private panel: HTMLElement | null = null;
  private replay: Replay | null = null;
  private tick = 0;
  private playing = false;
  private speed: (typeof SPEEDS)[number] = 4;
  private day = 1;
  private loadSeq = 0;
  private els: {
    play: HTMLButtonElement;
    day: HTMLInputElement;
    dayLabel: HTMLElement;
    clock: HTMLElement;
    time: HTMLInputElement;
    guests: HTMLElement;
    speeds: HTMLButtonElement[];
    weather: HTMLElement;
  } | null = null;
  private readonly onTick = (t: Ticker) => this.step(t.deltaMS / 1000);

  constructor(
    private world: World,
    private host: HTMLElement,
  ) {}

  get active(): boolean {
    return !!this.panel;
  }

  get state(): { day: number; tick: number; playing: boolean; speed: number; guests: number } {
    return { day: this.day, tick: this.tick, playing: this.playing, speed: this.speed, guests: this.world.guests.visibleCount };
  }

  async open(day = 1): Promise<void> {
    const g = state.game;
    const result = state.result;
    if (!g || !result) {
      toast('No results to replay yet.', 'info');
      return;
    }
    if (!this.panel) this.build();
    set('selected', null);
    state.replayActive = true;
    emit('replay');
    if (state.rival) set('rival', null);
    this.world.clearCursor();
    await this.loadDay(day);
  }

  close(): void {
    this.world.app.ticker.remove(this.onTick);
    this.playing = false;
    this.world.guests.setReplay(null, null, null);
    this.panel?.remove();
    this.panel = null;
    this.els = null;
    this.replay = null;
    state.replayActive = false;
    emit('replay');
  }

  async loadDay(day: number): Promise<void> {
    const g = state.game;
    const result = state.result;
    if (!g || !result) return;
    const days = result.weather.length || 30;
    this.day = Math.max(1, Math.min(days, Math.round(day)));
    const seq = ++this.loadSeq;
    this.syncUi();
    try {
      const r = await api.replay(g.id, result.month, this.day);
      if (seq !== this.loadSeq || !this.panel) return;
      this.replay = r;
      this.tick = 0;
      this.world.guests.setReplay(r, state.park, result.heat?.crowd ?? null);
      this.world.guests.update(0);
      this.syncUi();
    } catch (e) {
      toast(e instanceof ApiError ? e.message : 'Could not load the replay', 'error');
    }
  }

  play(on = !this.playing): void {
    this.playing = on;
    if (on) {
      if (this.replay && this.tick >= this.replay.ticks - 1) this.tick = 0;
      this.world.app.ticker.add(this.onTick);
    } else this.world.app.ticker.remove(this.onTick);
    this.syncUi();
  }

  setSpeed(s: (typeof SPEEDS)[number]): void {
    this.speed = s;
    this.syncUi();
  }

  seek(tick: number): void {
    const max = this.replay?.ticks ?? 720;
    this.tick = Math.max(0, Math.min(max - 0.001, tick));
    this.world.guests.update(this.tick);
    this.syncUi();
  }

  private step(dt: number): void {
    if (!this.replay || !this.playing) return;
    const max = this.replay.ticks || 720;
    this.tick += Math.min(dt, 0.1) * BASE_TICKS_PER_SEC * this.speed;
    if (this.tick >= max) {
      this.tick = max - 0.001;
      this.world.guests.update(this.tick);
      this.play(false);
      return;
    }
    this.world.guests.update(this.tick);
    this.syncUi(true);
  }

  private build(): void {
    const result = state.result;
    const days = result?.weather.length || 30;
    const play = h('button', { class: 'btn btn-primary play', testid: 'replay-play', onclick: () => this.play() }, '▶');
    const day = h('input', { type: 'range', min: 1, max: days, step: 1, value: 1, testid: 'replay-day' });
    day.addEventListener('input', () => void this.loadDay(Number(day.value)));
    const time = h('input', { type: 'range', min: 0, max: 720, step: 1, value: 0, testid: 'replay-time' });
    time.addEventListener('input', () => this.seek(Number(time.value)));
    const speeds = SPEEDS.map((s) => h('button', { class: 'btn btn-small speed', testid: `replay-speed-${s}`, onclick: () => this.setSpeed(s) }, `${s}×`));
    const dayLabel = h('span', { class: 'day-label', testid: 'replay-day-label' });
    const clock = h('span', { class: 'clock', testid: 'replay-clock' }, '09:00');
    const guests = h('span', { class: 'muted', testid: 'replay-guests' });
    const weather = h('span', { class: 'weather', testid: 'replay-weather' });
    this.els = { play, day, dayLabel, clock, time, guests, speeds, weather };
    this.panel = h(
      'div',
      { class: 'panel replay', testid: 'replay-panel' },
      h('div', { class: 'replay-row' }, h('strong', {}, `🎬 Replay · Month ${result?.month ?? ''}`), dayLabel, weather, h('span', { class: 'hud-spacer' }), h('button', { class: 'btn btn-icon btn-small', testid: 'replay-close', onclick: () => this.close(), title: 'Close replay' }, '✕')),
      h('div', { class: 'replay-row' }, h('span', { class: 'muted' }, 'Day'), day),
      h('div', { class: 'replay-row' }, play, clock, time, h('span', { class: 'speeds' }, ...speeds)),
      h('div', { class: 'replay-row' }, guests),
    );
    this.host.append(this.panel);
  }

  private lastUi = 0;
  private syncUi(throttle = false): void {
    const e = this.els;
    if (!e) return;
    const now = performance.now();
    if (throttle && now - this.lastUi < 100) return;
    this.lastUi = now;
    e.play.textContent = this.playing ? '❚❚' : '▶';
    e.play.dataset.playing = this.playing ? 'true' : 'false';
    e.play.title = this.playing ? 'Pause' : 'Play';
    e.day.value = String(this.day);
    e.dayLabel.textContent = `Day ${this.day}`;
    const w = state.result?.weather.find((d) => d.day === this.day) ?? state.result?.weather[this.day - 1];
    e.weather.textContent = w ? `${weatherIcon(w)} ${Math.round(w.temp)}°C` : '';
    e.clock.textContent = clockLabel(this.tick);
    e.time.max = String(this.replay?.ticks ?? 720);
    e.time.value = String(Math.floor(this.tick));
    e.speeds.forEach((b, i) => b.classList.toggle('active', SPEEDS[i] === this.speed));
    e.guests.textContent = this.replay ? `👥 ${this.world.guests.visibleCount} guests on screen` : 'Loading…';
  }
}
