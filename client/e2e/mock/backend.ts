import type { BrowserContext, Route, WebSocketRoute } from '@playwright/test';
import { CATALOG, ITEMS, STARTER, UNLOCKS } from './catalog';

// An in-memory stand-in for the Parkfolk API (contract + delta v2), used by *.mock.spec.ts to
// exercise the UI without the Python server. Several browser contexts can share one backend.

const W = 40;
const H = 40;
const [EX, EY] = CATALOG.map.entrance as [number, number];
type Json = Record<string, unknown>;

interface User { id: number; username: string; points: number; unlocks: string[]; clan: number | null; completed: Json[] }
interface Player { id: number; user_id: number; park_id: number; is_host: boolean; locked: boolean }
interface Obj { id: string; key: string; x: number; y: number; price: number }
interface Park {
  id: number; name: string; paths: number[]; objects: Obj[]; entry_price: number; staff: Record<string, number>;
  money: number; loan: number; rating: number; reputation: number; terrain: number[]; park_value: number; guests_last: number; best_guests: number; points: number; clan_tag: string | null; clan_id: number | null;
}
interface Game {
  id: number; name: string; mode: string; status: string; month: number; max_months: number; invite_code: string; turn_hours: number;
  scenario: string; difficulty: string; players: Player[]; parks: Park[]; results: Map<number, Map<number, Json>>; outcome: string | null; nextObj: number;
}
interface Clan { id: number; name: string; tag: string; points: number; invite_code: string; leader: number; members: number[]; unlocks: string[] }

class ApiFail extends Error {
  constructor(readonly status: number, readonly body: Json) { super(String(body.message ?? status)); }
}
const fail = (status: number, code: string, message: string, index?: number): never => {
  throw new ApiFail(status, { detail: { code, message, index: index ?? null } });
};

const SCENARIOS = [
  { key: 'meadow', name: 'Meadow Fields', description: 'Rolling grass and sunshine.', metric: 'park_value', target: 120_000, clan_only: false },
  { key: 'riverside', name: 'Riverside Bend', description: 'A lazy river cuts the land.', metric: 'guests', target: 45_000, clan_only: false },
  { key: 'misty_hollow', name: 'Misty Hollow', description: 'A rainy hollow round a lake.', metric: 'rating', target: 750, clan_only: false },
  { key: 'festival_grounds', name: 'Festival Grounds', description: 'Clan-only mega challenge.', metric: 'park_value', target: 300_000, clan_only: true },
];
const DIFFS = ['easy', 'normal', 'hard', 'expert'];
const TARGET_MUL: Record<string, number> = { easy: 0.7, normal: 1, hard: 1.3, expert: 1.6 };
const START_MONEY: Record<string, number> = { easy: 800_000, normal: 600_000, hard: 440_000, expert: 300_000 };

function terrainFor(scenario: string): number[] {
  const t = new Array(W * H).fill(0);
  if (scenario === 'riverside') for (let y = 0; y < H; y++) for (let dx = 0; dx < 2; dx++) t[y * W + 8 + Math.round(3 * Math.sin(y / 5)) + dx] = 1;
  if (scenario === 'misty_hollow') for (let y = 6; y < 14; y++) for (let x = 24; x < 34; x++) if ((x - 29) ** 2 / 25 + (y - 10) ** 2 / 16 < 1) t[y * W + x] = 1;
  return t;
}

export class MockBackend {
  private users = new Map<string, User & { password: string }>();
  private games: Game[] = [];
  private clans: Clan[] = [];
  private sockets = new Set<{ user: () => number | null; ws: WebSocketRoute }>();
  private seq = 1;
  /** Delay (ms) between the last lock and the results (simulates processing). */
  processingMs = 300;

  async attach(context: BrowserContext): Promise<void> {
    const session: { user: number | null } = { user: null };
    await context.route('**/api/**', (route) => this.handle(route, session));
    await context.routeWebSocket('**/api/ws', (ws) => {
      const entry = { user: () => session.user, ws };
      this.sockets.add(entry);
      ws.send(JSON.stringify({ type: 'hello' }));
      ws.onClose(() => this.sockets.delete(entry));
    });
  }

  private push(game: Game, msg: Json): void {
    const members = new Set(game.players.map((p) => p.user_id));
    for (const s of this.sockets) {
      const u = s.user();
      if (u !== null && members.has(u)) s.ws.send(JSON.stringify(msg));
    }
  }

  private async handle(route: Route, session: { user: number | null }): Promise<void> {
    const req = route.request();
    const url = new URL(req.url());
    const path = url.pathname.replace(/^\/api/, '');
    const body = (req.postDataJSON() ?? {}) as Json;
    try {
      const out = this.dispatch(req.method(), path, body, session);
      await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(out) });
    } catch (e) {
      if (e instanceof ApiFail) await route.fulfill({ status: e.status, contentType: 'application/json', body: JSON.stringify(e.body) });
      else await route.fulfill({ status: 500, contentType: 'application/json', body: JSON.stringify({ detail: String(e) }) });
    }
  }

  private userById(id: number): User {
    for (const u of this.users.values()) if (u.id === id) return u;
    return fail(401, 'unauthorized', 'Not logged in');
  }

  private dispatch(method: string, path: string, body: Json, session: { user: number | null }): unknown {
    const m = (re: RegExp) => path.match(re);
    if (method === 'POST' && path === '/auth/register') {
      const username = String(body.username ?? '').trim();
      if (!username || !body.password) fail(422, 'invalid', 'Username and password required');
      if (this.users.has(username)) fail(409, 'username_taken', 'That username is taken');
      const u = { id: this.seq++, username, password: String(body.password), points: 0, unlocks: [], clan: null, completed: [] };
      this.users.set(username, u);
      session.user = u.id;
      return { id: u.id, username };
    }
    if (method === 'POST' && path === '/auth/login') {
      const u = this.users.get(String(body.username));
      if (!u || u.password !== body.password) fail(401, 'bad_credentials', 'Wrong username or password');
      session.user = u!.id;
      return { id: u!.id, username: u!.username };
    }
    if (method === 'POST' && path === '/auth/logout') {
      session.user = null;
      return {};
    }
    if (session.user === null) return fail(401, 'unauthorized', 'Not logged in');
    const me = this.userById(session.user);
    if (method === 'GET' && path === '/auth/me') return { id: me.id, username: me.username };
    if (method === 'GET' && path === '/catalog') return CATALOG;
    if (method === 'GET' && path === '/scenarios') return this.scenarios(me);
    if (method === 'GET' && path === '/me/profile') return this.profile(me);
    if (method === 'POST' && path === '/me/unlock') {
      const o = UNLOCKS.find((x) => x.key === body.key) ?? fail(404, 'not_found', 'No such unlock');
      if (me.unlocks.includes(o.key)) fail(409, 'owned', 'Already unlocked');
      if (me.points < o.cost) fail(422, 'not_enough_points', 'Not enough points');
      me.points -= o.cost;
      me.unlocks.push(o.key);
      return this.profile(me);
    }
    if (method === 'POST' && path === '/clans') {
      if (me.clan) fail(409, 'in_clan', 'Leave your clan first');
      const c: Clan = { id: this.seq++, name: String(body.name), tag: String(body.tag).toUpperCase(), points: 0, invite_code: `CLAN${this.seq}`, leader: me.id, members: [me.id], unlocks: [] };
      this.clans.push(c);
      me.clan = c.id;
      return this.clanInfo(c, me);
    }
    if (method === 'POST' && path === '/clans/join') {
      const c = this.clans.find((x) => x.invite_code === body.invite_code) ?? fail(404, 'not_found', 'No clan with that code');
      if (me.clan) fail(409, 'in_clan', 'Leave your clan first');
      c.members.push(me.id);
      me.clan = c.id;
      return this.clanInfo(c, me);
    }
    if (method === 'POST' && path === '/clans/leave') {
      const c = this.clans.find((x) => x.id === me.clan);
      if (c) c.members = c.members.filter((id) => id !== me.id);
      me.clan = null;
      return {};
    }
    let r = m(/^\/clans\/(\d+)\/unlock$/);
    if (r && method === 'POST') {
      const c = this.clans.find((x) => x.id === Number(r![1])) ?? fail(404, 'not_found', 'No such clan');
      if (c.leader !== me.id) fail(403, 'not_leader', 'Only the clan leader can unlock');
      const o = UNLOCKS.find((x) => x.key === body.key) ?? fail(404, 'not_found', 'No such unlock');
      if (c.points < o.cost) fail(422, 'not_enough_points', 'Not enough clan points');
      c.points -= o.cost;
      c.unlocks.push(o.key);
      return this.clanInfo(c, me);
    }
    r = m(/^\/clans\/(\d+)$/);
    if (r && method === 'GET') return this.clanInfo(this.clans.find((x) => x.id === Number(r![1])) ?? fail(404, 'not_found', 'No such clan'), me);
    if (method === 'POST' && path === '/games') return this.createGame(me, body);
    if (method === 'GET' && path === '/games')
      return this.games
        .filter((g) => g.players.some((p) => p.user_id === me.id))
        .map((g) => ({ id: g.id, name: g.name, mode: g.mode, status: g.status, month: g.month, max_months: g.max_months, players: g.players.length }));
    if (method === 'POST' && path === '/games/join') {
      const g = this.games.find((x) => x.invite_code === String(body.invite_code).toUpperCase()) ?? fail(404, 'not_found', 'No game with that code');
      if (g.mode === 'solo') fail(409, 'solo', 'Solo games cannot be joined');
      if (!g.players.some((p) => p.user_id === me.id)) {
        if (g.status !== 'lobby') fail(409, 'started', 'That game has already started');
        const park = g.mode === 'coop' ? g.parks[0] : this.newPark(g, me);
        g.players.push({ id: this.seq++, user_id: me.id, park_id: park.id, is_host: false, locked: false });
      }
      return this.detail(g, me);
    }
    r = m(/^\/games\/(\d+)(\/.*)?$/);
    if (!r) return fail(404, 'not_found', `No route ${method} ${path}`);
    const g = this.games.find((x) => x.id === Number(r![1])) ?? fail(404, 'not_found', 'No such game');
    const player = g.players.find((p) => p.user_id === me.id) ?? fail(403, 'not_member', 'Not in this game');
    const rest = r[2] ?? '';
    const myPark = g.parks.find((p) => p.id === player.park_id)!;
    if (method === 'GET' && rest === '') return this.detail(g, me);
    if (method === 'POST' && rest === '/start') {
      if (!player.is_host) fail(403, 'not_host', 'Only the host can start');
      g.status = 'running';
      g.month = 1;
      return this.detail(g, me);
    }
    if (method === 'GET' && rest === '/park') return this.parkState(g, myPark, player.locked);
    r = m(/^\/games\/\d+\/parks\/(\d+)$/);
    if (r && method === 'GET') return this.parkState(g, g.parks.find((p) => p.id === Number(r![1])) ?? fail(404, 'not_found', 'No such park'), true);
    if (method === 'POST' && rest === '/park/actions') {
      if (g.status !== 'running') fail(409, 'turn_closed', 'The game is not running');
      if (player.locked) fail(409, 'turn_closed', 'You already ended this month');
      this.applyActions(g, myPark, (body.actions as Json[]) ?? []);
      return this.parkState(g, myPark, false);
    }
    if (method === 'POST' && rest === '/park/reset') {
      if (player.locked) fail(409, 'turn_closed', 'You already ended this month');
      return this.parkState(g, myPark, false);
    }
    if (method === 'POST' && rest === '/end-turn') {
      for (const p of g.players) if (p.park_id === player.park_id || p.id === player.id) if (p.user_id === me.id) p.locked = true;
      this.push(g, { type: 'turn_locked', game_id: g.id, player_id: player.id });
      if (g.players.every((p) => p.locked)) setTimeout(() => this.simulate(g), this.processingMs);
      return this.detail(g, me);
    }
    r = m(/^\/games\/\d+\/results\/(\d+)(\/replay\/(\d+))?$/);
    if (r && method === 'GET') {
      const res = g.results.get(Number(r[1]))?.get(myPark.id) ?? fail(404, 'not_found', 'No results for that month');
      if (r[3]) return this.replay(myPark, Number(r[3]), res);
      return res;
    }
    return fail(404, 'not_found', `No route ${method} ${path}`);
  }

  private completedLevel(me: User, scenario: string): number {
    return Math.max(-1, ...me.completed.filter((c) => c.scenario === scenario).map((c) => DIFFS.indexOf(String(c.difficulty))));
  }

  private scenarios(me: User): Json[] {
    const clan = this.clans.find((c) => c.id === me.clan);
    return SCENARIOS.map((s, i) => {
      const prev = SCENARIOS[i - 1];
      const unlocked = s.clan_only ? false : i === 0 || this.completedLevel(me, prev.key) >= 1;
      const clanUnlocked = s.clan_only ? (clan?.points ?? 0) >= 100 : unlocked;
      const done = this.completedLevel(me, s.key);
      return {
        key: s.key, name: s.name, description: s.description, clan_only: s.clan_only, goal: { metric: s.metric, target: s.target }, months: 12,
        unlocked, clan_unlocked: clanUnlocked, preview_terrain: terrainFor(s.key),
        difficulties: DIFFS.map((d, di) => ({
          key: d, unlocked: unlocked && di <= done + 1, clan_unlocked: clanUnlocked && di <= done + 1, completed: done >= di,
          target: Math.round(s.target * TARGET_MUL[d]),
        })),
      };
    });
  }

  private profile(me: User): Json {
    const clan = this.clans.find((c) => c.id === me.clan);
    return {
      user_id: me.id, username: me.username, points: me.points, unlocks: me.unlocks, clan: clan ? this.clanInfo(clan, me) : null, completed: me.completed,
      unlock_shop: UNLOCKS.map((o) => ({ ...o, owned: me.unlocks.includes(o.key) })),
    };
  }

  private clanInfo(c: Clan, me: User): Json {
    return {
      id: c.id, name: c.name, tag: c.tag, points: c.points, invite_code: c.members.includes(me.id) ? c.invite_code : null, leader_user_id: c.leader,
      members: c.members.map((id) => ({ user_id: id, username: this.userById(id).username })), unlocks: c.unlocks, completed: [],
    };
  }

  private newPark(g: Game, owner: User): Park {
    const name = `${owner.username}'s park`;
    const clan = this.clans.find((c) => c.id === owner.clan);
    const paths = new Array(W * H).fill(0);
    for (let y = EY - 3; y <= EY; y++) paths[y * W + EX] = 1;
    const p: Park = {
      id: this.seq++, name, paths, objects: [], entry_price: 10, staff: { handyman: 0, mechanic: 0, entertainer: 0 }, money: START_MONEY[g.difficulty] ?? 600_000,
      loan: 0, rating: 500, reputation: 0, terrain: terrainFor(g.scenario), park_value: 0, guests_last: 0, best_guests: 0, points: 0, clan_tag: clan?.tag ?? null, clan_id: clan?.id ?? null,
    };
    g.parks.push(p);
    return p;
  }

  private createGame(me: User, body: Json): Json {
    const scenario = String(body.scenario ?? 'meadow');
    const g: Game = {
      id: this.seq++, name: String(body.name ?? 'Park'), mode: String(body.mode ?? 'vs'), status: 'lobby', month: 0, max_months: Number(body.max_months ?? 12),
      invite_code: Math.random().toString(36).slice(2, 8).toUpperCase(), turn_hours: Number(body.turn_hours ?? 24), scenario, difficulty: String(body.difficulty ?? 'easy'),
      players: [], parks: [], results: new Map(), outcome: null, nextObj: 1,
    };
    const park = this.newPark(g, me);
    g.players.push({ id: this.seq++, user_id: me.id, park_id: park.id, is_host: true, locked: false });
    if (g.mode === 'solo') {
      g.status = 'running';
      g.month = 1;
    }
    this.games.push(g);
    return this.detail(g, me);
  }

  private detail(g: Game, me: User): Json {
    const player = g.players.find((p) => p.user_id === me.id)!;
    const s = SCENARIOS.find((x) => x.key === g.scenario)!;
    const last = g.results.size ? Math.max(...g.results.keys()) : null;
    return {
      id: g.id, name: g.name, mode: g.mode, status: g.status, month: g.month, max_months: g.max_months, invite_code: g.invite_code, turn_hours: g.turn_hours,
      deadline: g.status === 'running' ? new Date(Date.now() + g.turn_hours * 3600_000).toISOString() : null,
      players: g.players.map((p) => ({ id: p.id, user_id: p.user_id, username: this.userById(p.user_id).username, is_host: p.is_host, locked: p.locked, park_id: p.park_id })),
      parks: g.parks.map((p) => ({
        id: p.id, name: p.name, player_ids: g.players.filter((x) => x.park_id === p.id).map((x) => x.id), park_value: p.park_value, rating: p.rating,
        guests_last_month: p.guests_last, clan_id: p.clan_id, clan_tag: p.clan_tag,
        goal_progress: s.metric === 'guests' ? p.best_guests : s.metric === 'rating' ? p.rating : p.park_value, outcome: g.status === 'finished' ? g.outcome : null,
      })),
      me: player.id, my_park: player.park_id, scenario: g.scenario, scenario_name: s.name, difficulty: g.difficulty,
      goal: { metric: s.metric, target: Math.round(s.target * TARGET_MUL[g.difficulty]) }, last_result_month: last, processing: g.players.every((p) => p.locked) && g.status === 'running',
      points_so_far: g.parks.find((p) => p.id === player.park_id)?.points ?? 0, winner_park_id: null, outcome: g.status === 'finished' ? g.outcome : null, points_awarded: g.status === 'finished' ? 50 : null,
    };
  }

  private available(): string[] {
    return [...STARTER];
  }

  private parkState(g: Game, p: Park, locked: boolean): Json {
    return {
      park_id: p.id, name: p.name, month: g.month, w: W, h: H, paths: p.paths, objects: p.objects, entry_price: p.entry_price, staff: p.staff, money: p.money, loan: p.loan,
      rating: p.rating, reputation: p.reputation, locked, terrain: p.terrain, available: this.available(),
    };
  }

  private occupied(p: Park): Set<number> {
    const s = new Set<number>();
    for (const o of p.objects) {
      const it = ITEMS.find((i) => i.key === o.key)!;
      for (let dy = 0; dy < it.h; dy++) for (let dx = 0; dx < it.w; dx++) s.add((o.y + dy) * W + o.x + dx);
    }
    return s;
  }

  private applyActions(g: Game, park: Park, actions: Json[]): void {
    const draft: Park = structuredClone(park);
    actions.forEach((a, i) => {
      const bad = (msg: string) => fail(422, 'invalid_action', msg, i);
      switch (a.type) {
        case 'build_path': {
          const tiles = a.tiles as [number, number][];
          const cost = (a.kind === 'queue' ? CATALOG.queue_cost : CATALOG.path_cost) * tiles.length;
          if (cost > draft.money) bad('Not enough money');
          const occ = this.occupied(draft);
          for (const [x, y] of tiles) {
            if (x < 0 || y < 0 || x >= W || y >= H) bad('Out of bounds');
            if (draft.terrain[y * W + x] === 1) bad('Cannot build on water');
            if (occ.has(y * W + x)) bad('Something is in the way');
            draft.paths[y * W + x] = a.kind === 'queue' ? 2 : 1;
          }
          draft.money -= cost;
          break;
        }
        case 'remove_path':
          for (const [x, y] of a.tiles as [number, number][]) {
            if (x === EX && y >= EY - 3) bad('The entrance path is fixed');
            draft.paths[y * W + x] = 0;
          }
          break;
        case 'place': {
          const it = ITEMS.find((x) => x.key === a.key) ?? bad('Unknown item');
          const x = Number(a.x);
          const y = Number(a.y);
          if (!this.available().includes(it.key)) bad('Locked item');
          if (it.cost > draft.money) bad('Not enough money');
          const occ = this.occupied(draft);
          for (let dy = 0; dy < it.h; dy++)
            for (let dx = 0; dx < it.w; dx++) {
              const tx = x + dx;
              const ty = y + dy;
              if (tx < 0 || ty < 0 || tx >= W || ty >= H) bad('Out of bounds');
              const idx = ty * W + tx;
              if (occ.has(idx) || draft.paths[idx] || draft.terrain[idx]) bad('Something is in the way');
            }
          draft.money -= it.cost;
          draft.objects.push({ id: `o${g.nextObj++}`, key: it.key, x, y, price: it.default_price });
          break;
        }
        case 'remove': {
          const o = draft.objects.find((x) => x.id === a.id) ?? bad('No such object');
          draft.money += Math.round(ITEMS.find((x) => x.key === o.key)!.cost * 0.5);
          draft.objects = draft.objects.filter((x) => x.id !== a.id);
          break;
        }
        case 'set_price':
          if (a.target === 'park') draft.entry_price = Number(a.price);
          else (draft.objects.find((x) => x.id === a.target) ?? bad('No such object')).price = Number(a.price);
          break;
        case 'set_staff':
          draft.staff[String(a.role)] = Number(a.count);
          break;
        case 'loan': {
          const amt = Number(a.amount);
          if (draft.loan + amt > 1_000_000 || draft.loan + amt < 0 || draft.money + amt < 0) bad('Loan limit');
          draft.loan += amt;
          draft.money += amt;
          break;
        }
        default:
          bad('Unknown action');
      }
    });
    Object.assign(park, draft);
  }

  private simulate(g: Game): void {
    const month = g.month;
    const perPark = new Map<number, Json>();
    const board: Json[] = [];
    for (const p of g.parks) {
      const rides = p.objects.filter((o) => ITEMS.find((i) => i.key === o.key)?.kind === 'ride');
      const guests = 300 + rides.length * 1800 + p.objects.length * 120;
      const pathTiles = p.paths.map((v, i) => (v ? i : -1)).filter((i) => i >= 0);
      const crowd = Array.from({ length: 12 }, (_, hr) => {
        const arr = new Array(W * H).fill(0);
        const peak = Math.sin(((hr + 0.5) / 12) * Math.PI);
        for (const i of pathTiles) arr[i] = Math.round(peak * (5 + (i % 7)));
        return arr;
      });
      const litter = new Array(W * H).fill(0);
      const mood = new Array(W * H).fill(0);
      for (const i of pathTiles) {
        litter[i] = (i * 13) % 10;
        mood[i] = ((i * 7) % 20) - 5;
      }
      const income = { entry: guests * p.entry_price, rides: rides.length * guests * 20, shops: guests * 8 };
      const expenses = { wages: Object.values(p.staff).reduce((a, b) => a + b, 0) * 3600, upkeep: rides.length * 6000, interest: Math.round(p.loan * 0.01), stock: Math.round(guests * 0.4) };
      const profit = income.entry + income.rides + income.shops - expenses.wages - expenses.upkeep - expenses.interest - expenses.stock;
      p.money += profit;
      p.rating = Math.min(999, 450 + rides.length * 80);
      p.park_value = p.objects.reduce((s, o) => s + ITEMS.find((i) => i.key === o.key)!.cost, 0);
      p.guests_last = guests;
      p.best_guests = Math.max(p.best_guests, guests);
      board.push({ park_id: p.id, name: p.name, park_value: p.park_value, rating: p.rating, goal_progress: p.park_value, guests }); // like the server: no clan_tag here
      perPark.set(p.id, {
        month, guests, income, expenses, profit, rating: p.rating, park_value: p.park_value, share: 1 / g.parks.length,
        weather: Array.from({ length: 30 }, (_, d) => ({ day: d + 1, temp: 14 + ((d * 7) % 12), rain: d % 6 === 4 })),
        events: month === 1 ? [{ key: 'heatwave', name: 'Heatwave', text: 'A sunny spell brought extra visitors.' }] : [],
        thoughts: [
          { key: 'fun', text: 'This park is fun!', count: Math.round(guests * 0.3) },
          { key: 'hungry', text: "I'm hungry", count: Math.round(guests * 0.1) },
        ],
        heat: { crowd, litter, mood },
        rides: rides.map((o) => ({ id: o.id, riders: Math.round(guests * 0.6), income: Math.round(guests * 1.2), breakdowns: 1, avg_wait: 6, queue_capacity: 26, turned_away: Math.round(guests * 0.05) })),
        leaderboard: board,
        points_earned: Math.floor(guests / 5000) + Math.floor(p.rating / 100),
        goal_progress: p.park_value,
      });
    }
    g.results.set(month, perPark);
    for (const p of g.parks) p.points += (perPark.get(p.id)?.points_earned as number) ?? 0;
    for (const pl of g.players) {
      pl.locked = false;
      const pts = (perPark.get(pl.park_id)?.points_earned as number) ?? 0;
      const u = this.userById(pl.user_id);
      u.points += pts;
      const clan = this.clans.find((c) => c.id === u.clan);
      if (clan) clan.points += pts;
    }
    if (month >= g.max_months) {
      g.status = 'finished';
      g.outcome = 'won';
    } else g.month = month + 1;
    this.push(g, { type: 'month_ready', game_id: g.id, month });
    if (g.status === 'finished') this.push(g, { type: 'game_over', game_id: g.id });
  }

  private replay(p: Park, day: number, res: Json): Json {
    const pathTiles = p.paths.map((v, i) => (v ? i : -1)).filter((i) => i >= 0);
    const set = new Set(pathTiles);
    const n = Math.min(60, Math.max(5, Math.round((res.guests as number) / 100)));
    let seed = day * 9973;
    const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
    const guests = Array.from({ length: n }, (_, k) => {
      let cur = EY * W + EX;
      const path = [cur];
      for (let s = 0; s < 120; s++) {
        const x = cur % W;
        const y = Math.floor(cur / W);
        const opts = [[x + 1, y], [x - 1, y], [x, y + 1], [x, y - 1]].filter(([a, b]) => a >= 0 && b >= 0 && a < W && b < H && set.has(b * W + a)).map(([a, b]) => b * W + a);
        if (!opts.length) break;
        cur = opts[Math.floor(rnd() * opts.length)];
        path.push(cur);
        // Sometimes step inside an attraction for a while: -1 per minute inside.
        if (rnd() < 0.08) for (let m = 0; m < 6; m++) path.push(-1);
      }
      return { color: Math.floor(rnd() * 0xffffff), start: Math.floor((k / n) * 500), path };
    });
    return { day, ticks: 720, guests };
  }
}
