import { api, ApiError, type Difficulty, type GameSummary, type Mode, type ScenarioInfo } from '../api';
import { MODE_LABEL, state } from '../game/state';
import { go } from '../router';
import { clear, goalLabel, goalValue, h } from './dom';
import { toast } from './toast';

// Home screen: my games, host a new game (mode → scenario → difficulty), join by invite code.

const MODES: { key: Mode; blurb: string; icon: string }[] = [
  { key: 'solo', blurb: 'Just you and your park.', icon: '🧑' },
  { key: 'coop', blurb: 'Friends build one park together.', icon: '🤝' },
  { key: 'vs', blurb: 'Everyone builds their own park. Best park wins.', icon: '⚔️' },
  { key: 'clan_vs', blurb: 'Clans build together and compete against other clans.', icon: '🛡️' },
];

export const DIFFICULTIES: { key: Difficulty; label: string }[] = [
  { key: 'easy', label: 'Easy' },
  { key: 'normal', label: 'Normal' },
  { key: 'hard', label: 'Hard' },
  { key: 'expert', label: 'Expert' },
];

const SCENARIO_REQUIRES: Record<string, string> = {
  riverside: 'Complete Meadow Fields on Normal or harder',
  misty_hollow: 'Complete Riverside Bend on Normal or harder',
  festival_grounds: 'Clan only — your clan needs 100 clan points',
};

export function scenarioRequirement(s: ScenarioInfo): string {
  return SCENARIO_REQUIRES[s.key] ?? (s.clan_only ? 'Clan only' : 'Locked');
}

const STATUS_LABEL = { lobby: 'Waiting to start', running: 'Running', finished: 'Finished' } as const;

export function mountLobby(root: HTMLElement, nav: HTMLElement): () => void {
  let mode: Mode = 'vs';
  let scenarioKey = 'meadow';
  let difficulty: Difficulty = 'easy';
  let scenarios: ScenarioInfo[] = [];
  let alive = true;

  const gamesList = h('div', { class: 'game-list', testid: 'lobby-games' }, h('p', { class: 'muted' }, 'Loading your games…'));
  const name = h('input', { testid: 'lobby-host-name', placeholder: 'Sunny Acres', maxlength: 40, value: `${state.user?.username ?? 'My'}'s park` });
  const modeRow = h('div', { class: 'choice-row modes' });
  const scenarioRow = h('div', { class: 'choice-grid scenarios', testid: 'lobby-scenarios' });
  const difficultyRow = h('div', { class: 'choice-row difficulties' });
  const months = h(
    'select',
    { testid: 'lobby-host-months' },
    h('option', { value: '' }, 'Scenario length'),
    ...[3, 6, 12, 24].map((m) => h('option', { value: m }, `${m} months`)),
  );
  const hours = h(
    'select',
    { testid: 'lobby-host-hours' },
    ...[1, 6, 12, 24, 48].map((n) => h('option', { value: n, selected: n === 24 }, `${n} h per turn`)),
  );
  const submit = h('button', { class: 'btn btn-primary btn-big', type: 'submit', testid: 'lobby-host-submit' }, 'Create game');
  const hostError = h('div', { class: 'form-error', testid: 'lobby-host-error', role: 'alert' });
  const joinCode = h('input', { testid: 'lobby-join-code', placeholder: 'e.g. K7PZ2Q', maxlength: 16, autocapitalize: 'characters' });
  const joinError = h('div', { class: 'form-error', testid: 'lobby-join-error', role: 'alert' });

  function selectable(s: ScenarioInfo): boolean {
    if (s.clan_only && mode !== 'clan_vs') return false;
    return s.unlocked || (mode === 'clan_vs' && s.clan_unlocked);
  }

  function diffSelectable(s: ScenarioInfo | undefined, d: Difficulty): boolean {
    if (!s) return d === 'easy' || d === 'normal';
    const info = s.difficulties.find((x) => x.key === d);
    if (!info) return false;
    return info.unlocked || (mode === 'clan_vs' && info.clan_unlocked);
  }

  function render() {
    clear(modeRow);
    for (const m of MODES) {
      modeRow.append(
        h(
          'button',
          {
            type: 'button',
            class: `choice ${mode === m.key ? 'selected' : ''}`,
            testid: `lobby-mode-${m.key}`,
            'aria-pressed': mode === m.key ? 'true' : 'false',
            onclick: () => {
              mode = m.key;
              fixSelection();
              render();
            },
          },
          h('span', { class: 'choice-icon' }, m.icon),
          h('strong', {}, MODE_LABEL[m.key]),
          h('small', {}, m.blurb),
        ),
      );
    }
    clear(scenarioRow);
    if (!scenarios.length) scenarioRow.append(h('p', { class: 'muted' }, 'Loading scenarios…'));
    for (const s of scenarios) {
      const ok = selectable(s);
      const done = s.difficulties.filter((d) => d.completed).map((d) => d.key);
      scenarioRow.append(
        h(
          'button',
          {
            type: 'button',
            class: `choice scenario ${scenarioKey === s.key ? 'selected' : ''} ${ok ? '' : 'locked'}`,
            testid: `lobby-scenario-${s.key}`,
            disabled: !ok,
            'aria-pressed': scenarioKey === s.key ? 'true' : 'false',
            onclick: () => {
              scenarioKey = s.key;
              fixSelection();
              render();
            },
          },
          h('canvas', { class: 'scenario-preview', width: 64, height: 40, 'data-terrain': s.key }),
          h('strong', {}, ok ? '' : '🔒 ', s.name),
          h('small', {}, s.description),
          h('small', { class: 'goal' }, `🎯 ${goalLabel(s.goal.metric)} ${goalValue(s.goal.metric, s.goal.target)} · ${s.months} months`),
          ok ? null : h('small', { class: 'requirement', testid: `lobby-scenario-${s.key}-requirement` }, scenarioRequirement(s)),
          done.length ? h('small', { class: 'completed' }, `✓ Completed: ${done.join(', ')}`) : null,
        ),
      );
    }
    scenarioRow.querySelectorAll<HTMLCanvasElement>('canvas.scenario-preview').forEach((c) => {
      const s = scenarios.find((x) => x.key === c.dataset.terrain);
      if (s) drawPreview(c, s.preview_terrain);
    });
    clear(difficultyRow);
    const s = scenarios.find((x) => x.key === scenarioKey);
    for (const d of DIFFICULTIES) {
      const ok = diffSelectable(s, d.key);
      const info = s?.difficulties.find((x) => x.key === d.key);
      difficultyRow.append(
        h(
          'button',
          {
            type: 'button',
            class: `choice small ${difficulty === d.key ? 'selected' : ''} ${ok ? '' : 'locked'}`,
            testid: `lobby-difficulty-${d.key}`,
            disabled: !ok,
            title: ok ? '' : 'Complete the previous difficulty first',
            'aria-pressed': difficulty === d.key ? 'true' : 'false',
            onclick: () => {
              difficulty = d.key;
              render();
            },
          },
          h('strong', {}, ok ? '' : '🔒 ', d.label),
          info && s ? h('small', {}, `${goalValue(s.goal.metric, info.target)}`) : null,
          info?.completed ? h('small', { class: 'completed' }, '✓') : null,
        ),
      );
    }
    submit.textContent = mode === 'solo' ? 'Start playing' : 'Create game';
  }

  function fixSelection() {
    const s = scenarios.find((x) => x.key === scenarioKey);
    if (scenarios.length && (!s || !selectable(s))) {
      const first = scenarios.find(selectable);
      if (first) scenarioKey = first.key;
    }
    const cur = scenarios.find((x) => x.key === scenarioKey);
    if (!diffSelectable(cur, difficulty)) {
      const d = DIFFICULTIES.find((x) => diffSelectable(cur, x.key));
      if (d) difficulty = d.key;
    }
  }

  async function host(e: Event) {
    e.preventDefault();
    hostError.textContent = '';
    submit.disabled = true;
    try {
      const g = await api.createGame({
        name: name.value.trim() || 'My park',
        mode,
        scenario: scenarioKey,
        difficulty,
        max_months: months.value ? Number(months.value) : undefined,
        turn_hours: Number(hours.value),
      });
      go({ name: 'game', id: g.id });
    } catch (err) {
      hostError.textContent = err instanceof ApiError ? err.message : 'Could not create the game.';
    } finally {
      submit.disabled = false;
    }
  }

  async function join(e: Event) {
    e.preventDefault();
    joinError.textContent = '';
    const code = joinCode.value.trim();
    if (!code) return;
    try {
      const g = await api.join(code);
      go({ name: 'game', id: g.id });
    } catch (err) {
      joinError.textContent = err instanceof ApiError ? err.message : 'Could not join.';
    }
  }

  function renderGames(games: GameSummary[]) {
    clear(gamesList);
    if (!games.length) {
      gamesList.append(h('p', { class: 'muted empty' }, 'No games yet — host one or join a friend.'));
      return;
    }
    for (const g of games) {
      gamesList.append(
        h(
          'button',
          { class: `game-row status-${g.status}`, testid: `lobby-game-${g.id}`, onclick: () => go({ name: 'game', id: g.id }) },
          h('span', { class: 'badge mode' }, MODE_LABEL[g.mode] ?? g.mode),
          h('strong', { class: 'game-name' }, g.name),
          h('span', { class: 'muted' }, g.status === 'lobby' ? STATUS_LABEL.lobby : `${STATUS_LABEL[g.status]} · Month ${g.month}/${g.max_months}`),
          h('span', { class: 'muted' }, `👥 ${g.players}`),
          g.host ? h('span', { class: 'muted', testid: `game-host-${g.id}` }, `host ${g.host}`) : null,
        ),
      );
    }
  }

  const screen = h(
    'div',
    { class: 'screen lobby-screen', testid: 'screen-lobby' },
    nav,
    h(
      'main',
      { class: 'lobby-grid' },
      h('section', { class: 'card' }, h('h2', {}, 'My games'), gamesList),
      h(
        'section',
        { class: 'card host-card' },
        h('h2', {}, 'Host a game'),
        h(
          'form',
          { onsubmit: host, testid: 'lobby-host-form' },
          h('label', { class: 'field' }, h('span', {}, 'Game name'), name),
          h('div', { class: 'field' }, h('span', {}, 'Mode'), modeRow),
          h('div', { class: 'field' }, h('span', {}, 'Scenario'), scenarioRow),
          h('div', { class: 'field' }, h('span', {}, 'Difficulty'), difficultyRow),
          h('div', { class: 'field-row' }, h('label', { class: 'field' }, h('span', {}, 'Length'), months), h('label', { class: 'field' }, h('span', {}, 'Turn time'), hours)),
          hostError,
          submit,
        ),
      ),
      h(
        'section',
        { class: 'card join-card' },
        h('h2', {}, 'Join a friend'),
        h(
          'form',
          { onsubmit: join, testid: 'lobby-join-form' },
          h('label', { class: 'field' }, h('span', {}, 'Invite code'), joinCode),
          joinError,
          h('button', { class: 'btn btn-secondary', type: 'submit', testid: 'lobby-join-submit' }, 'Join game'),
        ),
      ),
    ),
  );
  render();
  root.append(screen);

  api
    .listGames()
    .then((g) => alive && renderGames(g))
    .catch((e) => {
      if (!alive) return;
      renderGames([]);
      toast(e instanceof ApiError ? e.message : 'Could not load games', 'error');
    });
  api
    .scenarios()
    .then((s) => {
      if (!alive) return;
      scenarios = s;
      fixSelection();
      render();
    })
    .catch(() => {
      if (!alive) return;
      scenarios = [];
      clear(scenarioRow);
      scenarioRow.append(h('p', { class: 'form-error' }, 'Could not load scenarios.'));
    });

  return () => {
    alive = false;
    screen.remove();
  };
}

/** Tiny terrain thumbnail (grass/water) for a scenario. */
export function drawPreview(c: HTMLCanvasElement, terrain: number[]): void {
  const ctx = c.getContext('2d');
  if (!ctx) return;
  const n = Math.round(Math.sqrt(terrain.length)) || 40;
  ctx.fillStyle = '#8fd16a';
  ctx.fillRect(0, 0, c.width, c.height);
  if (!terrain.length) return;
  const sx = c.width / n;
  const sy = c.height / n;
  ctx.fillStyle = '#4fb3e8';
  for (let i = 0; i < terrain.length; i++) {
    if (terrain[i] === 1) ctx.fillRect((i % n) * sx, Math.floor(i / n) * sy, Math.ceil(sx), Math.ceil(sy));
  }
}
