import { ApiError } from '../api';
import { endTurn, viewRival } from '../game/session';
import { emit, hasRivals, iAmLocked, me, MODE_LABEL, on, state } from '../game/state';
import { go } from '../router';
import { append, calendarMonth, clear, goalLabel, goalValue, h, money, num } from './dom';
import { toast } from './toast';

// In-game heads-up display: game info, money, rating, deadline, players, goal, rivals, End month.

export function formatCountdown(ms: number): string {
  if (ms <= 0) return 'any moment';
  const s = Math.floor(ms / 1000);
  const d = Math.floor(s / 86400);
  const hh = Math.floor((s % 86400) / 3600);
  const mm = Math.floor((s % 3600) / 60);
  const ss = s % 60;
  if (d > 0) return `${d}d ${hh}h`;
  if (hh > 0) return `${hh}h ${String(mm).padStart(2, '0')}m`;
  return `${mm}m ${String(ss).padStart(2, '0')}s`;
}

/** Latest value of the scenario goal metric. */
export function goalProgress(): number {
  const g = state.game;
  if (!g?.goal) return 0;
  const mine = g.parks.find((p) => p.id === g.my_park);
  if (typeof mine?.goal_progress === 'number') return mine.goal_progress;
  if (state.result && typeof state.result.goal_progress === 'number') return state.result.goal_progress;
  if (g.goal.metric === 'park_value') return mine?.park_value ?? 0;
  if (g.goal.metric === 'rating') return mine?.rating ?? state.park?.rating ?? 0;
  return 0;
}

export function mountHud(host: HTMLElement): () => void {
  const top = h('div', { class: 'hud-top', testid: 'hud' });
  const side = h('div', { class: 'hud-side' });
  const deadline = h('span', { class: 'hud-stat deadline', testid: 'hud-deadline' });
  const endBtn = h('button', { class: 'btn btn-primary end-month', testid: 'hud-end-month', onclick: () => void doEnd() });
  host.append(top, side);

  async function doEnd() {
    endBtn.disabled = true;
    try {
      await endTurn();
      toast(state.game?.processing ? 'Simulating your month…' : 'Month ended — waiting for the others.', 'good');
    } catch (e) {
      toast(e instanceof ApiError ? e.message : 'Could not end the month', 'error');
    }
    renderEnd();
  }

  function renderEnd() {
    const g = state.game;
    if (!g) return;
    let label = 'End month';
    let disabled = false;
    let st = 'ready';
    if (g.status === 'finished') {
      label = 'Game over';
      disabled = true;
      st = 'finished';
    } else if (g.processing) {
      label = 'Simulating month…';
      disabled = true;
      st = 'processing';
    } else if (iAmLocked()) {
      label = 'Waiting for others…';
      disabled = true;
      st = 'locked';
    } else if (!state.park) {
      disabled = true;
    }
    endBtn.textContent = label;
    endBtn.disabled = disabled || !!state.rival;
    endBtn.dataset.state = st;
  }

  function tickDeadline() {
    const g = state.game;
    if (!g?.deadline || g.status !== 'running') {
      deadline.textContent = '';
      deadline.hidden = true;
      return;
    }
    deadline.hidden = false;
    const ms = new Date(g.deadline).getTime() - Date.now();
    deadline.textContent = `⏳ ${formatCountdown(ms)}`;
    deadline.title = `Month closes at ${new Date(g.deadline).toLocaleString()}`;
    deadline.classList.toggle('urgent', ms < 3600_000);
  }

  function render() {
    const g = state.game;
    const park = state.park;
    clear(top);
    clear(side);
    if (!g) return;
    const cal = calendarMonth(g.month || 1);
    append(top, [
      h('button', { class: 'btn btn-icon', testid: 'hud-back', title: 'All games', onclick: () => go({ name: 'home' }) }, '←'),
      h('div', { class: 'hud-title' }, h('strong', { testid: 'hud-game-name' }, g.name), h('span', { class: `badge mode mode-${g.mode}`, testid: 'hud-mode' }, MODE_LABEL[g.mode] ?? g.mode)),
      h('span', { class: 'hud-stat', testid: 'hud-month', title: `${cal.name} · ${cal.season}` }, `${cal.icon} Month ${g.month} / ${g.max_months}`, h('small', {}, ` ${cal.name}`)),
      h('span', { class: 'hud-stat money', testid: 'hud-money' }, park ? money(park.money) : '—'),
      h('span', { class: 'hud-stat', testid: 'hud-rating', title: 'Park rating' }, `⭐ ${park ? num(park.rating) : '—'}`),
      deadline,
      h('span', { class: 'hud-spacer' }),
      state.result ? h('button', { class: 'btn btn-small btn-ghost', testid: 'hud-results', onclick: () => emit('show-results') }, `📊 Month ${state.result.month} results`) : null,
      endBtn,
    ]);
    tickDeadline();
    renderEnd();

    // goal
    if (g.goal) {
      const prog = goalProgress();
      const pct = Math.max(0, Math.min(100, (prog / Math.max(1, g.goal.target)) * 100));
      side.append(
        h(
          'div',
          { class: 'panel goal', testid: 'hud-goal' },
          h('div', { class: 'panel-title' }, `🎯 ${g.scenario_name || 'Goal'}`, h('small', { class: 'muted' }, ` · ${cap(g.difficulty)}`)),
          h('div', { class: 'goal-text' }, `${goalLabel(g.goal.metric)}: `, h('strong', { testid: 'hud-goal-progress' }, goalValue(g.goal.metric, prog)), ` / ${goalValue(g.goal.metric, g.goal.target)}`),
          h('div', { class: 'bar' }, h('div', { class: 'bar-fill', style: `width:${pct.toFixed(1)}%`, testid: 'hud-goal-bar', 'data-pct': pct.toFixed(1) })),
          typeof g.points_so_far === 'number' ? h('div', { class: 'goal-points muted', testid: 'hud-points' }, `★ ${num(g.points_so_far)} points earned so far`) : null,
        ),
      );
    }
    // players
    side.append(
      h(
        'div',
        { class: 'panel players' },
        h('div', { class: 'panel-title' }, 'Players'),
        h(
          'ul',
          { testid: 'hud-players' },
          ...g.players.map((p) => {
            const park = g.parks.find((x) => x.id === p.park_id);
            return h(
              'li',
              { testid: `hud-player-${p.id}`, class: p.locked ? 'locked' : '', 'data-locked': p.locked ? 'true' : 'false' },
              h('span', { class: 'avatar' }, p.username.slice(0, 1).toUpperCase()),
              p.username,
              park?.clan_tag ? h('span', { class: 'clan-tag' }, ` [${park.clan_tag}]`) : null,
              p.id === me()?.id ? h('small', { class: 'muted' }, ' (you)') : null,
              h('span', { class: 'check' }, p.locked ? ' ✓' : ''),
            );
          }),
        ),
      ),
    );
    // rivals
    if (hasRivals(g.mode)) {
      const rivals = g.parks.filter((p) => p.id !== g.my_park);
      side.append(
        h(
          'div',
          { class: 'panel rivals' },
          h('div', { class: 'panel-title' }, 'Rival parks'),
          rivals.length
            ? h(
                'ul',
                { testid: 'hud-rivals' },
                ...rivals.map((p) =>
                  h(
                    'li',
                    {},
                    h(
                      'button',
                      { class: `rival ${state.rival?.parkId === p.id ? 'active' : ''}`, testid: `hud-rival-${p.id}`, onclick: () => void viewRival(p.id) },
                      p.clan_tag ? h('span', { class: 'clan-tag' }, `[${p.clan_tag}] `) : null,
                      h('strong', {}, p.name),
                      h('small', { class: 'muted' }, ` ${money(p.park_value)} · ⭐ ${num(p.rating)}`),
                    ),
                  ),
                ),
              )
            : h('p', { class: 'muted small' }, 'No rivals yet.'),
        ),
      );
    }
  }

  render();
  const timer = window.setInterval(tickDeadline, 1000);
  const offs = [on('game', render), on('park', render), on('result', render), on('rival', render), on('replay', renderEnd)];
  return () => {
    window.clearInterval(timer);
    offs.forEach((o) => o());
    top.remove();
    side.remove();
  };
}

function cap(s: string): string {
  return s ? s[0].toUpperCase() + s.slice(1) : s;
}
