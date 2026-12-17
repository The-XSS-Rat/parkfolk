import { api, ApiError, type GameDetail, type ServerPush } from '../api';
import { toast } from '../ui/toast';
import { emit, on, set, setCatalog, state } from './state';

// Keeps the open game in sync: initial load, WebSocket pushes, 15 s polling fallback, results.

let gid: number | null = null;
let pollTimer: number | null = null;
let ws: WebSocket | null = null;
let wsRetry = 0;
let wsTimer: number | null = null;
let loading = 0;

export function sessionBusy(): boolean {
  return loading > 0;
}

function seenKey(g: GameDetail): string {
  return `parkfolk:seen:${g.id}:${g.me}`;
}

let pendingShow = false;

export function markResultSeen(month: number): void {
  pendingShow = false;
  if (state.game) localStorage.setItem(seenKey(state.game), String(month));
}

/** True (once) when new results arrived before the park view was listening. */
export function takePendingResults(): boolean {
  const p = pendingShow;
  pendingShow = false;
  return p;
}

function lastSeen(g: GameDetail): number {
  return Number(localStorage.getItem(seenKey(g)) ?? 0);
}

async function tracked<T>(p: Promise<T>): Promise<T> {
  loading++;
  try {
    return await p;
  } finally {
    loading--;
  }
}

export async function ensureCatalog(): Promise<void> {
  if (!state.catalog) setCatalog(await tracked(api.catalog()));
}

export async function loadProfile(): Promise<void> {
  try {
    set('profile', await tracked(api.profile()));
  } catch {
    /* profile is optional for rendering */
  }
}

export async function openGame(id: number): Promise<GameDetail> {
  closeGame();
  gid = id;
  set('rival', null);
  set('result', null);
  set('park', null);
  await ensureCatalog();
  const g = await tracked(api.game(id));
  set('game', g);
  if (g.status !== 'lobby') await loadPark();
  await checkResults(g, true);
  void loadProfile();
  connectWs();
  pollTimer = window.setInterval(() => void refreshGame().catch(() => undefined), 15_000);
  return g;
}

export function closeGame(): void {
  gid = null;
  if (pollTimer) window.clearInterval(pollTimer);
  pollTimer = null;
  if (wsTimer) window.clearTimeout(wsTimer);
  wsTimer = null;
  if (ws) {
    ws.onclose = null;
    ws.close();
  }
  ws = null;
  state.game = null;
  state.park = null;
  state.rival = null;
  state.result = null;
  state.replayActive = false;
  state.selected = null;
  state.tool = { kind: 'select' };
}

export async function loadPark(): Promise<void> {
  if (gid === null) return;
  set('park', await tracked(api.park(gid)));
}

/** Re-fetch the game; reload the park when the month advanced; pop results when new ones exist. */
export async function refreshGame(): Promise<void> {
  if (gid === null) return;
  const prev = state.game;
  const g = await tracked(api.game(gid));
  if (gid !== g.id) return;
  set('game', g);
  const monthChanged = !prev || prev.month !== g.month || prev.status !== g.status || prev.processing !== g.processing;
  if (g.status !== 'lobby' && (monthChanged || !state.park)) await loadPark();
  await checkResults(g, false);
}

async function checkResults(g: GameDetail, initial: boolean): Promise<void> {
  const m = g.last_result_month;
  if (!m) return;
  const unseen = m > lastSeen(g);
  if (state.result?.month !== m) {
    try {
      set('result', await tracked(api.result(g.id, m)));
    } catch (e) {
      if (!initial) console.warn('could not load results', e);
      return;
    }
  }
  if (unseen) {
    pendingShow = true;
    emit('show-results');
  }
}

export async function startGame(): Promise<void> {
  if (gid === null) return;
  set('game', await tracked(api.start(gid)));
  await loadPark();
}

export async function endTurn(): Promise<void> {
  if (gid === null) return;
  const g = await tracked(api.endTurn(gid));
  set('game', g);
  await checkResults(g, false);
}

export async function viewRival(parkId: number): Promise<void> {
  if (gid === null || !state.game) return;
  const info = state.game.parks.find((p) => p.id === parkId);
  try {
    const park = await tracked(api.rivalPark(gid, parkId));
    set('selected', null);
    set('rival', { parkId, name: info?.name ?? park.name, park });
  } catch (e) {
    toast(e instanceof ApiError ? e.message : 'Could not open that park', 'error');
  }
}

export function exitRival(): void {
  set('rival', null);
}

function connectWs(): void {
  if (gid === null || typeof WebSocket === 'undefined') return;
  const proto = location.protocol === 'https:' ? 'wss' : 'ws';
  try {
    ws = new WebSocket(`${proto}://${location.host}/api/ws`);
  } catch {
    return;
  }
  ws.onopen = () => (wsRetry = 0);
  ws.onmessage = (ev) => {
    let msg: ServerPush;
    try {
      msg = JSON.parse(String(ev.data)) as ServerPush;
    } catch {
      return;
    }
    if (msg.type === 'hello' || msg.game_id !== gid) return;
    if (msg.type === 'month_ready') {
      toast('The month is over — results are in!', 'good');
      void refreshGame().catch(() => undefined);
    } else if (msg.type === 'game_over') {
      toast('The game is over — see how you did!', 'good');
      void refreshGame().catch(() => undefined);
    } else if (msg.type === 'turn_locked') {
      void refreshGame().catch(() => undefined);
    }
  };
  ws.onclose = () => {
    ws = null;
    if (gid === null) return;
    const delay = Math.min(30_000, 1000 * 2 ** wsRetry++);
    wsTimer = window.setTimeout(connectWs, delay);
  };
}

on('reload', () => {
  void refreshGame()
    .then(loadPark)
    .catch(() => undefined);
});
