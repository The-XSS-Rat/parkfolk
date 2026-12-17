import { api, ApiError, type MonthResult } from '../api';
import { markResultSeen } from '../game/session';
import { hasRivals, item, set, state } from '../game/state';
import { calendarMonth, goalLabel, goalValue, h, money, num } from './dom';
import { toast } from './toast';

// Month results modal: summary, finances, weather, event, thoughts, rides, leaderboard, game end.

const THOUGHT_ICON: Record<string, string> = {
  queue_too_long: '⏱️',
  queue_full: '🚧',
  cant_reach: '🧭',
  lost: '🗺️',
  too_expensive: '💸',
  scenery_great: '🌸',
  crowded: '👥',
  dirty: '🗑️',
  hungry_no_food: '🍔',
  thirsty_no_drink: '🥤',
  need_toilet: '🚻',
  great_ride: '🎢',
  rain: '☔',
};

const EVENT_ICON: Record<string, string> = { heatwave: '🔥', festival: '🎉', wet_month: '🌧️', inspection: '📋' };

export function weatherIcon(d: { temp: number; rain: boolean }): string {
  if (d.rain) return d.temp < 3 ? '🌨️' : '🌧️';
  if (d.temp >= 24) return '☀️';
  if (d.temp >= 14) return '🌤️';
  return '☁️';
}

export interface ResultsHandlers {
  onReplay: () => void;
  onHeat: () => void;
}

let open: HTMLElement | null = null;

export function closeResults(): void {
  open?.remove();
  open = null;
}

export function isResultsOpen(): boolean {
  return !!open;
}

export function showResults(handlers: ResultsHandlers, result: MonthResult | null = state.result): void {
  closeResults();
  const g = state.game;
  if (!g || !result) return;
  markResultSeen(Math.max(result.month, g.last_result_month ?? 0));
  const cal = calendarMonth(result.month);
  const income = result.income.entry + result.income.rides + result.income.shops;
  const expenses = result.expenses.wages + result.expenses.upkeep + result.expenses.interest + result.expenses.stock;
  const isFinal = g.status === 'finished' && result.month === g.last_result_month;
  const objectName = (id: string) => {
    const o = state.park?.objects.find((x) => x.id === id);
    return o ? (item(o.key)?.name ?? o.key) : id;
  };
  const myPark = g.my_park;

  const nav = (delta: number) => async () => {
    const m = result.month + delta;
    if (m < 1 || m > (g.last_result_month ?? 0)) return;
    try {
      const r = await api.result(g.id, m);
      set('result', r);
      showResults(handlers, r);
    } catch (e) {
      toast(e instanceof ApiError ? e.message : 'Could not load that month', 'error');
    }
  };

  const stat = (label: string, value: string, id: string, cls = '') => h('div', { class: `stat ${cls}` }, h('small', {}, label), h('strong', { testid: id }, value));

  const modal = h(
    'div',
    { class: 'modal-backdrop', testid: 'results-backdrop', onclick: (e: Event) => e.target === e.currentTarget && closeResults() },
    h(
      'div',
      { class: 'modal results', role: 'dialog', 'aria-modal': 'true', testid: 'results-modal', 'data-month': result.month },
      h(
        'div',
        { class: 'modal-head' },
        h('button', { class: 'btn btn-icon btn-small', testid: 'results-prev', disabled: result.month <= 1, onclick: nav(-1), title: 'Previous month' }, '‹'),
        h('h2', {}, `${cal.icon} Month ${result.month} — ${cal.name}`),
        h('button', { class: 'btn btn-icon btn-small', testid: 'results-next', disabled: result.month > (g.last_result_month ?? 0), onclick: nav(1), title: 'Next month' }, '›'),
        h('span', { class: 'hud-spacer' }),
        h('button', { class: 'btn btn-icon', testid: 'results-close', onclick: closeResults, title: 'Close' }, '✕'),
      ),
      isFinal
        ? h(
            'div',
            { class: `outcome outcome-${g.outcome ?? 'none'}`, testid: 'results-outcome', 'data-outcome': g.outcome ?? '' },
            h('strong', {}, g.outcome === 'won' ? '🏆 Scenario complete — you won!' : g.outcome === 'lost' ? '🌧️ The goal was not reached this time.' : '🏁 The game is over.'),
            g.points_awarded !== null && g.points_awarded !== undefined ? h('span', { class: 'points' }, '★ +', h('span', { testid: 'results-points-awarded' }, String(g.points_awarded)), ' points awarded') : null,
            g.winner_park_id && hasRivals(g.mode) ? h('span', {}, ` Winner: ${g.parks.find((p) => p.id === g.winner_park_id)?.name ?? '—'}`) : null,
          )
        : null,
      h(
        'div',
        { class: 'stats-grid' },
        stat('Guests', num(result.guests), 'results-guests', 'big'),
        stat('Income', money(income), 'results-income', 'good'),
        stat('Expenses', money(expenses), 'results-expenses', 'bad'),
        stat('Profit', money(result.profit), 'results-profit', result.profit >= 0 ? 'good' : 'bad'),
        stat('Rating', num(result.rating), 'results-rating'),
        stat('Park value', money(result.park_value), 'results-park-value'),
        stat('Visitor share', `${Math.round(result.share * 100)}%`, 'results-share'),
        stat('Points earned', `★ ${num(result.points_earned ?? 0)}`, 'results-points', 'points'),
      ),
      g.goal
        ? h('div', { class: 'goal-line', testid: 'results-goal' }, `🎯 ${goalLabel(g.goal.metric)}: ${goalValue(g.goal.metric, result.goal_progress ?? 0)} / ${goalValue(g.goal.metric, g.goal.target)}`)
        : null,
      h(
        'div',
        { class: 'finance' },
        h(
          'table',
          { class: 'mini', testid: 'results-finance' },
          h('tr', {}, h('td', {}, 'Entry tickets'), h('td', {}, money(result.income.entry))),
          h('tr', {}, h('td', {}, 'Rides'), h('td', {}, money(result.income.rides))),
          h('tr', {}, h('td', {}, 'Shops'), h('td', {}, money(result.income.shops))),
          h('tr', { class: 'neg' }, h('td', {}, 'Wages'), h('td', {}, money(-result.expenses.wages))),
          h('tr', { class: 'neg' }, h('td', {}, 'Upkeep'), h('td', {}, money(-result.expenses.upkeep))),
          h('tr', { class: 'neg' }, h('td', {}, 'Stock'), h('td', {}, money(-result.expenses.stock))),
          h('tr', { class: 'neg' }, h('td', {}, 'Interest'), h('td', {}, money(-result.expenses.interest))),
        ),
        h(
          'div',
          { class: 'side' },
          h('h3', {}, 'Weather'),
          h(
            'div',
            { class: 'weather-strip', testid: 'results-weather' },
            ...result.weather.map((d) => h('span', { class: `wday ${d.rain ? 'rain' : ''}`, title: `Day ${d.day}: ${Math.round(d.temp)}°C${d.rain ? ', rain' : ''}` }, weatherIcon(d), h('small', {}, `${Math.round(d.temp)}°`))),
          ),
          ...result.events.map((ev) =>
            h('div', { class: 'event-card', testid: 'results-event', 'data-event': ev.key }, h('span', { class: 'event-icon' }, EVENT_ICON[ev.key] ?? '📰'), h('div', {}, h('strong', {}, ev.name), h('p', {}, ev.text))),
          ),
        ),
      ),
      h('h3', {}, 'What guests were thinking'),
      result.thoughts.length
        ? h(
            'ul',
            { class: 'thoughts', testid: 'results-thoughts' },
            ...[...result.thoughts]
              .sort((a, b) => b.count - a.count)
              .slice(0, 6)
              .map((t) => h('li', { 'data-key': t.key }, h('span', { class: 'thought-icon' }, THOUGHT_ICON[t.key] ?? '💭'), h('span', {}, `“${t.text}”`), h('strong', { class: 'count' }, `×${num(t.count)}`))),
          )
        : h('p', { class: 'muted' }, 'No strong opinions this month.'),
      result.rides.length
        ? h(
            'table',
            { class: 'rides-table', testid: 'results-rides' },
            h(
              'thead',
              {},
              h('tr', {}, h('th', {}, 'Attraction'), h('th', {}, 'Riders'), h('th', {}, 'Avg wait'), h('th', {}, 'Turned away'), h('th', {}, 'Income'), h('th', {}, 'Breakdowns')),
            ),
            h(
              'tbody',
              {},
              ...result.rides.map((r) => {
                const away = r.turned_away ?? 0;
                return h(
                  'tr',
                  { 'data-id': r.id },
                  h('td', {}, objectName(r.id)),
                  h('td', {}, num(r.riders)),
                  h('td', {}, r.avg_wait != null ? `${Math.round(r.avg_wait)} min` : '–'),
                  h(
                    'td',
                    {
                      class: away > r.riders * 0.1 ? 'bad' : '',
                      testid: `results-ride-away-${r.id}`,
                      title: away ? 'The queue was full. A longer queue line holds more guests.' : '',
                    },
                    num(away),
                  ),
                  h('td', {}, money(r.income)),
                  h('td', {}, String(r.breakdowns)),
                );
              }),
            ),
          )
        : null,
      result.leaderboard.length > 1 || hasRivals(g.mode)
        ? h(
            'div',
            {},
            h('h3', {}, 'Leaderboard'),
            h(
              'ol',
              { class: 'leaderboard', testid: 'results-leaderboard' },
              ...result.leaderboard.map((row) => {
                const tag = row.clan_tag ?? g.parks.find((p) => p.id === row.park_id)?.clan_tag ?? null;
                const metric = g.goal?.metric ?? 'park_value';
                return h(
                  'li',
                  { class: row.park_id === myPark ? 'mine' : '', 'data-park': row.park_id },
                  tag ? h('span', { class: 'clan-tag', testid: `results-leaderboard-clan-${row.park_id}` }, `[${tag}]`) : null,
                  h('strong', {}, row.name),
                  metric !== 'park_value' && row.goal_progress !== undefined
                    ? h('span', { title: goalLabel(metric) }, goalValue(metric, row.goal_progress))
                    : h('span', {}, money(row.park_value)),
                  h('span', {}, `⭐ ${num(row.rating)}`),
                );
              }),
            ),
          )
        : null,
      h(
        'div',
        { class: 'modal-actions' },
        h(
          'button',
          {
            class: 'btn btn-secondary',
            testid: 'results-heatmap',
            onclick: () => {
              closeResults();
              handlers.onHeat();
            },
          },
          '🌡️ Heat maps',
        ),
        h(
          'button',
          {
            class: 'btn btn-primary',
            testid: 'results-replay',
            onclick: () => {
              closeResults();
              handlers.onReplay();
            },
          },
          '▶ Watch the replay',
        ),
        h('button', { class: 'btn btn-ghost', testid: 'results-continue', onclick: closeResults }, g.status === 'finished' ? 'Close' : 'Back to building'),
      ),
    ),
  );
  document.body.append(modal);
  open = modal;
  const esc = (e: KeyboardEvent) => {
    if (e.key === 'Escape') {
      closeResults();
      window.removeEventListener('keydown', esc);
    }
  };
  window.addEventListener('keydown', esc);
}
