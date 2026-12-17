// Typed client for the server contract (docs/superpowers/plans/2026-12-17-milestone-1.md, "Contract").
// Everything lives under /api, JSON in and out, session cookie auth.

export type Mode = 'solo' | 'coop' | 'vs' | 'clan_vs';
export type Difficulty = 'easy' | 'normal' | 'hard' | 'expert';
export type GoalMetric = 'park_value' | 'guests' | 'rating';

export interface Goal {
  metric: GoalMetric;
  target: number;
}
export type GameStatus = 'lobby' | 'running' | 'finished';

export interface User {
  id: number;
  username: string;
}

export interface GameSummary {
  id: number;
  name: string;
  mode: Mode;
  status: GameStatus;
  month: number;
  max_months: number;
  players: number;
  host?: string | null;
}

export interface PlayerInfo {
  id: number;
  user_id: number;
  username: string;
  is_host: boolean;
  locked: boolean;
  park_id: number;
}

export interface ParkInfo {
  id: number;
  name: string;
  player_ids: number[];
  park_value: number;
  rating: number;
  guests_last_month: number;
  clan_id: number | null;
  clan_tag: string | null;
  /** Progress on the scenario goal (for a guests goal: best single month). */
  goal_progress?: number;
  outcome?: 'won' | 'lost' | null;
}

export interface GameDetail extends Omit<GameSummary, 'players'> {
  invite_code: string;
  turn_hours: number;
  deadline: string | null;
  players: PlayerInfo[];
  parks: ParkInfo[];
  me: number;
  my_park: number | null;
  scenario: string;
  scenario_name: string;
  difficulty: Difficulty;
  goal: Goal;
  last_result_month: number | null;
  processing: boolean;
  winner_park_id: number | null;
  /** For me / my team, at game end. */
  outcome: 'won' | 'lost' | null;
  /** Points I was awarded at game end. */
  points_awarded: number | null;
  /** Points I have earned in this game so far. */
  points_so_far?: number;
}

export interface ScenarioDifficulty {
  key: Difficulty;
  unlocked: boolean;
  clan_unlocked: boolean;
  completed: boolean;
  target: number;
}

export interface ScenarioInfo {
  key: string;
  name: string;
  description: string;
  clan_only: boolean;
  goal: Goal;
  months: number;
  unlocked: boolean;
  clan_unlocked: boolean;
  difficulties: ScenarioDifficulty[];
  preview_terrain: number[];
}

export interface UnlockOffer {
  key: string;
  name: string;
  cost: number;
  items: string[];
  owned: boolean;
}

export interface ClanInfo {
  id: number;
  name: string;
  tag: string;
  points: number;
  /** Only present for members. */
  invite_code?: string | null;
  leader_user_id: number;
  members: { user_id: number; username: string }[];
  unlocks: string[];
  completed: { scenario: string; difficulty: Difficulty }[];
}

export interface Profile {
  user_id: number;
  username: string;
  points: number;
  unlocks: string[];
  clan: ClanInfo | null;
  completed: { scenario: string; difficulty: Difficulty; mode: Mode }[];
  unlock_shop: UnlockOffer[];
}

export type ItemKind = 'ride' | 'shop' | 'scenery';

export interface CatalogItem {
  key: string;
  kind: ItemKind;
  name: string;
  w: number;
  h: number;
  cost: number;
  entrance: [number, number] | null;
  default_price: number;
  theme: string | null;
  indoor: boolean;
  excitement: number;
  intensity: number;
  capacity: number;
  cycle_min: number;
  upkeep: number;
  sells: string | null;
}

export interface StaffRole {
  role: string;
  name: string;
  wage: number;
}

export interface Catalog {
  items: CatalogItem[];
  staff: StaffRole[];
  path_cost: number;
  queue_cost: number;
  map: { w: number; h: number; entrance: [number, number] };
}

export interface PlacedObject {
  id: string;
  key: string;
  x: number;
  y: number;
  price: number;
}

export interface ParkState {
  park_id: number;
  name: string;
  month: number;
  w: number;
  h: number;
  /** length w*h; 0 none, 1 path, 2 queue; index = y*w + x */
  paths: number[];
  objects: PlacedObject[];
  entry_price: number;
  staff: Record<string, number>;
  money: number;
  loan: number;
  rating: number;
  reputation: number;
  locked: boolean;
  /** length w*h; 0 grass, 1 water (not buildable, not walkable). */
  terrain: number[];
  /** Catalog keys this team may build. */
  available: string[];
}

export type Tile = [number, number];

export type Action =
  | { type: 'build_path'; tiles: Tile[]; kind: 'path' | 'queue' }
  | { type: 'remove_path'; tiles: Tile[] }
  | { type: 'place'; key: string; x: number; y: number }
  | { type: 'remove'; id: string }
  | { type: 'set_price'; target: 'park' | string; price: number }
  | { type: 'set_staff'; role: string; count: number }
  | { type: 'loan'; amount: number };

export interface WeatherDay {
  day: number;
  temp: number;
  rain: boolean;
}

export interface MonthResult {
  month: number;
  guests: number;
  income: { entry: number; rides: number; shops: number };
  expenses: { wages: number; upkeep: number; interest: number; stock: number };
  profit: number;
  rating: number;
  park_value: number;
  share: number;
  weather: WeatherDay[];
  events: { key: string; name: string; text: string }[];
  thoughts: { key: string; text: string; count: number }[];
  heat: { crowd: number[][]; litter: number[]; mood: number[] };
  rides: {
    id: string;
    riders: number;
    income: number;
    breakdowns: number;
    avg_wait?: number;
    queue_capacity?: number;
    /** Guests who found the queue full and walked off. */
    turned_away?: number;
  }[];
  /** Sorted by goal_progress (best first). Rows carry clan_tag; older results may not, so fall back to GameDetail.parks. */
  leaderboard: {
    park_id: number;
    name: string;
    park_value: number;
    rating: number;
    goal_progress?: number;
    guests?: number;
    clan_tag?: string | null;
  }[];
  /** Points earned this month by each player on this team. */
  points_earned: number;
  /** Current value of the scenario goal metric. */
  goal_progress: number;
  goal?: Goal;
  money?: number;
  reputation?: number;
  avg_mood?: number;
  rating_parts?: Record<string, number>;
}

export interface ReplayGuest {
  color: number;
  start: number;
  /** Tile index per minute; -1 = inside a ride or shop (hidden, not tweened). */
  path: number[];
}

export interface Replay {
  day: number;
  ticks: number;
  guests: ReplayGuest[];
}

export type ServerPush =
  | { type: 'month_ready'; game_id: number; month: number }
  | { type: 'turn_locked'; game_id: number; player_id: number }
  | { type: 'game_over'; game_id: number }
  | { type: 'hello'; game_id?: number };

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
    readonly index: number | null = null,
  ) {
    super(message);
    this.name = 'ApiError';
  }
}

/** Track in-flight requests so the test API can wait for the app to settle. */
let inflight = 0;
export function inflightRequests(): number {
  return inflight;
}

const BASE = '/api';

function parseError(status: number, body: unknown): ApiError {
  // Accept both FastAPI's {detail: {...}} and a bare {code, message, index} body.
  const bare = body as { code?: unknown; message?: unknown; detail?: unknown } | null;
  const detail = bare && bare.detail === undefined && (typeof bare.code === 'string' || typeof bare.message === 'string') ? bare : bare?.detail;
  if (detail && typeof detail === 'object' && !Array.isArray(detail)) {
    const d = detail as { code?: string; message?: string; index?: number };
    return new ApiError(status, d.code ?? 'error', d.message ?? `Request failed (${status})`, d.index ?? null);
  }
  if (typeof detail === 'string') return new ApiError(status, 'error', detail);
  if (Array.isArray(detail)) {
    // FastAPI validation errors: [{loc, msg, type}]
    const first = detail[0] as { msg?: string } | undefined;
    return new ApiError(status, 'validation', first?.msg ?? 'Invalid request');
  }
  return new ApiError(status, 'error', `Request failed (${status})`);
}

export async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  inflight++;
  try {
    const res = await fetch(BASE + path, {
      method,
      credentials: 'same-origin',
      headers: body === undefined ? {} : { 'Content-Type': 'application/json' },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
    const text = await res.text();
    let data: unknown = null;
    if (text) {
      try {
        data = JSON.parse(text);
      } catch {
        data = null;
      }
    }
    if (!res.ok) throw parseError(res.status, data);
    return data as T;
  } catch (e) {
    if (e instanceof ApiError) throw e;
    throw new ApiError(0, 'network', 'Cannot reach the park server. Is it running?');
  } finally {
    inflight--;
  }
}

export const api = {
  register: (username: string, email: string, password: string) =>
    request<User>('POST', '/auth/register', { username, email, password }),
  login: (username: string, password: string) => request<User>('POST', '/auth/login', { username, password }),
  logout: () => request<Record<string, never>>('POST', '/auth/logout'),
  me: () => request<User>('GET', '/auth/me'),
  catalog: () => request<Catalog>('GET', '/catalog'),
  createGame: (body: {
    name: string;
    mode: Mode;
    scenario: string;
    difficulty: Difficulty;
    max_months?: number;
    turn_hours?: number;
  }) => request<GameDetail>('POST', '/games', body),
  listGames: () => request<GameSummary[]>('GET', '/games'),
  game: (gid: number) => request<GameDetail>('GET', `/games/${gid}`),
  join: (invite_code: string) => request<GameDetail>('POST', '/games/join', { invite_code }),
  start: (gid: number) => request<GameDetail>('POST', `/games/${gid}/start`),
  park: (gid: number) => request<ParkState>('GET', `/games/${gid}/park`),
  rivalPark: (gid: number, parkId: number) => request<ParkState>('GET', `/games/${gid}/parks/${parkId}`),
  actions: (gid: number, actions: Action[]) => request<ParkState>('POST', `/games/${gid}/park/actions`, { actions }),
  resetPark: (gid: number) => request<ParkState>('POST', `/games/${gid}/park/reset`),
  endTurn: (gid: number) => request<GameDetail>('POST', `/games/${gid}/end-turn`),
  result: (gid: number, month: number) => request<MonthResult>('GET', `/games/${gid}/results/${month}`),
  scenarios: () => request<ScenarioInfo[]>('GET', '/scenarios'),
  profile: () => request<Profile>('GET', '/me/profile'),
  unlock: (key: string) => request<Profile>('POST', '/me/unlock', { key }),
  createClan: (name: string, tag: string) => request<ClanInfo>('POST', '/clans', { name, tag }),
  joinClan: (invite_code: string) => request<ClanInfo>('POST', '/clans/join', { invite_code }),
  leaveClan: () => request<Record<string, never>>('POST', '/clans/leave'),
  clan: (id: number) => request<ClanInfo>('GET', `/clans/${id}`),
  clanUnlock: (id: number, key: string) => request<ClanInfo>('POST', `/clans/${id}/unlock`, { key }),
  replay: (gid: number, month: number, day: number) =>
    request<Replay>('GET', `/games/${gid}/results/${month}/replay/${day}`),
};
