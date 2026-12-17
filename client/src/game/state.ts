import type { Catalog, CatalogItem, GameDetail, Mode, MonthResult, ParkState, PlayerInfo, Profile, User } from '../api';

export type HeatMode = 'off' | 'crowd' | 'litter' | 'mood';

/** A rival's committed park opened read-only (VS mode). */
export interface RivalView {
  parkId: number;
  name: string;
  park: ParkState;
}

export type Tool =
  | { kind: 'select' }
  | { kind: 'path'; path: 'path' | 'queue' }
  | { kind: 'bulldoze' }
  | { kind: 'place'; key: string };

export interface AppState {
  user: User | null;
  profile: Profile | null;
  catalog: Catalog | null;
  game: GameDetail | null;
  /** My draft park (in co-op: the shared park). */
  park: ParkState | null;
  rival: RivalView | null;
  /** The month result currently loaded (latest by default). */
  result: MonthResult | null;
  heat: { mode: HeatMode; hour: number };
  replayActive: boolean;
  tool: Tool;
  /** Selected placed object id (opens the object panel). */
  selected: string | null;
}

export const state: AppState = {
  user: null,
  profile: null,
  catalog: null,
  game: null,
  park: null,
  rival: null,
  result: null,
  heat: { mode: 'off', hour: 3 },
  replayActive: false,
  tool: { kind: 'select' },
  selected: null,
};

export type Topic =
  | 'user'
  | 'profile'
  | 'catalog'
  | 'game'
  | 'park'
  | 'rival'
  | 'result'
  | 'heat'
  | 'replay'
  | 'reload'
  | 'tool'
  | 'selected'
  | 'show-results';

type Listener = () => void;
const listeners = new Map<Topic, Set<Listener>>();

export function on(topic: Topic, fn: Listener): () => void {
  let set = listeners.get(topic);
  if (!set) listeners.set(topic, (set = new Set()));
  set.add(fn);
  return () => set.delete(fn);
}

export function emit(topic: Topic): void {
  for (const fn of [...(listeners.get(topic) ?? [])]) {
    try {
      fn();
    } catch (e) {
      console.error(`listener for ${topic} failed`, e);
    }
  }
}

export function set<K extends keyof AppState>(key: K, value: AppState[K], topic: Topic = key as Topic): void {
  state[key] = value;
  emit(topic);
}

const itemIndex = new Map<string, CatalogItem>();
export function setCatalog(c: Catalog): void {
  itemIndex.clear();
  for (const it of c.items) itemIndex.set(it.key, it);
  set('catalog', c);
}

export function item(key: string): CatalogItem | undefined {
  return itemIndex.get(key);
}

export function me(): PlayerInfo | undefined {
  const g = state.game;
  return g?.players.find((p) => p.id === g.me);
}

/** True when this player has ended their month (can no longer edit). */
export function iAmLocked(): boolean {
  const p = me();
  if (p?.locked) return true;
  return !isShared(state.game?.mode) && !!state.park?.locked;
}

export function canEdit(): boolean {
  const g = state.game;
  return !!g && g.status === 'running' && !g.processing && !!state.park && !state.rival && !state.replayActive && !iAmLocked();
}

/** The park currently shown in the world: a rival's (read-only) or mine. */
export function shownPark(): ParkState | null {
  return state.rival?.park ?? state.park;
}

export const MODE_LABEL: Record<Mode, string> = { solo: 'Solo', coop: 'Co-op', vs: 'VS', clan_vs: 'Clan VS' };

/** Modes where other teams' parks exist (rivals list + leaderboard). */
export function hasRivals(mode: Mode | undefined): boolean {
  return mode === 'vs' || mode === 'clan_vs';
}

export function isShared(mode: Mode | undefined): boolean {
  return mode === 'coop' || mode === 'clan_vs';
}
