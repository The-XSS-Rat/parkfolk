import { api, ApiError, type Profile } from '../api';
import { set, setCatalog, state } from '../game/state';
import { go } from '../router';
import { clear, h } from './dom';
import { toast } from './toast';

// Profile: points, unlock shop, completed scenarios.

const SCENARIO_NAMES: Record<string, string> = {
  meadow: 'Meadow Fields',
  riverside: 'Riverside Bend',
  misty_hollow: 'Misty Hollow',
  festival_grounds: 'Festival Grounds',
};

export function scenarioName(key: string): string {
  return SCENARIO_NAMES[key] ?? key;
}

export function itemName(key: string): string {
  const it = state.catalog?.items.find((i) => i.key === key);
  return it?.name ?? key.replace(/_/g, ' ');
}

export function mountProfile(root: HTMLElement, nav: () => HTMLElement): () => void {
  const body = h('main', { class: 'profile' });
  const screen = h('div', { class: 'screen profile-screen', testid: 'screen-profile' }, nav(), body);
  root.append(screen);
  let alive = true;

  function render(p: Profile | null) {
    clear(body);
    if (!p) {
      body.append(h('p', { class: 'muted' }, 'Loading profile…'));
      return;
    }
    // refresh the nav (points pill)
    screen.firstElementChild?.replaceWith(nav());
    body.append(
      h(
        'section',
        { class: 'card profile-head' },
        h('div', { class: 'avatar big' }, p.username.slice(0, 1).toUpperCase()),
        h('div', {}, h('h2', {}, p.username), p.clan ? h('button', { class: 'link', testid: 'profile-clan', onclick: () => go({ name: 'clan' }) }, `[${p.clan.tag}] ${p.clan.name}`) : h('button', { class: 'link', testid: 'profile-clan', onclick: () => go({ name: 'clan' }) }, 'Not in a clan — create or join one')),
        h('div', { class: 'points-big' }, h('small', {}, 'Points'), h('strong', { testid: 'profile-points' }, `★ ${p.points}`)),
      ),
      h(
        'section',
        { class: 'card' },
        h('h2', {}, 'Unlock shop'),
        h('p', { class: 'muted' }, 'Earn points every month (guests and rating) and by completing scenarios. Spend them on new rides and scenery sets.'),
        h(
          'div',
          { class: 'unlock-grid', testid: 'profile-unlocks' },
          ...p.unlock_shop.map((o) => {
            const affordable = p.points >= o.cost;
            return h(
              'div',
              { class: `unlock-card ${o.owned ? 'owned' : ''}`, testid: `profile-unlock-${o.key}`, 'data-owned': o.owned ? 'true' : 'false' },
              h('strong', {}, o.name),
              h('small', { class: 'muted' }, o.items.map(itemName).join(', ')),
              o.owned
                ? h('span', { class: 'badge good' }, '✓ Unlocked')
                : h(
                    'button',
                    {
                      class: 'btn btn-primary btn-small',
                      testid: `profile-unlock-${o.key}-buy`,
                      disabled: !affordable,
                      title: affordable ? '' : `You need ${o.cost - p.points} more points`,
                      onclick: async (e: Event) => {
                        (e.currentTarget as HTMLButtonElement).disabled = true;
                        try {
                          const np = await api.unlock(o.key);
                          set('profile', np);
                          toast(`Unlocked ${o.name}!`, 'good');
                          render(np);
                        } catch (err) {
                          toast(err instanceof ApiError ? err.message : 'Could not unlock', 'error');
                          render(state.profile);
                        }
                      },
                    },
                    `★ ${o.cost} — Unlock`,
                  ),
            );
          }),
        ),
      ),
      h(
        'section',
        { class: 'card' },
        h('h2', {}, 'Completed scenarios'),
        p.completed.length
          ? h(
              'ul',
              { class: 'completed-list', testid: 'profile-completed' },
              ...p.completed.map((c) => h('li', {}, '🏆 ', h('strong', {}, scenarioName(c.scenario)), ` · ${c.difficulty} · ${c.mode}`)),
            )
          : h('p', { class: 'muted', testid: 'profile-completed' }, 'None yet — win a scenario to unlock harder ones.'),
      ),
    );
  }

  render(state.profile);
  api
    .profile()
    .then((p) => {
      if (!alive) return;
      set('profile', p);
      render(p);
    })
    .catch((e) => alive && toast(e instanceof ApiError ? e.message : 'Could not load profile', 'error'));
  if (!state.catalog) {
    api
      .catalog()
      .then((c) => {
        setCatalog(c);
        if (alive) render(state.profile);
      })
      .catch(() => undefined);
  }

  return () => {
    alive = false;
    screen.remove();
  };
}
