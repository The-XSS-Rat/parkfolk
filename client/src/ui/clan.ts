import { api, ApiError, type ClanInfo } from '../api';
import { set, setCatalog, state } from '../game/state';
import { clear, h } from './dom';
import { itemName, scenarioName } from './profile';
import { toast } from './toast';

// Clan page: create / join, or (as a member) members, points, invite code, unlocks, leave.

export function mountClan(root: HTMLElement, nav: () => HTMLElement): () => void {
  const body = h('main', { class: 'clan' });
  const screen = h('div', { class: 'screen clan-screen', testid: 'screen-clan' }, nav(), body);
  root.append(screen);
  let alive = true;
  let confirmLeave = false;

  async function reload() {
    try {
      const p = await api.profile();
      if (!alive) return;
      set('profile', p);
      let clan = p.clan;
      if (clan) {
        try {
          clan = await api.clan(clan.id);
        } catch {
          /* fall back to the profile copy */
        }
      }
      render(clan);
    } catch (e) {
      if (alive) toast(e instanceof ApiError ? e.message : 'Could not load clan', 'error');
    }
  }

  function noClan() {
    const name = h('input', { testid: 'clan-create-name', placeholder: 'The Coaster Crew', maxlength: 32 });
    const tag = h('input', { testid: 'clan-create-tag', placeholder: 'CCR', maxlength: 5, autocapitalize: 'characters' });
    const code = h('input', { testid: 'clan-join-code', placeholder: 'Invite code' });
    body.append(
      h('section', { class: 'card' }, h('h2', {}, 'Clans'), h('p', { class: 'muted' }, 'Clans play Clan VS games together, earn clan points, and unlock clan-only scenarios like Festival Grounds.')),
      h(
        'section',
        { class: 'card' },
        h('h2', {}, 'Create a clan'),
        h(
          'form',
          {
            testid: 'clan-create-form',
            onsubmit: async (e: Event) => {
              e.preventDefault();
              try {
                await api.createClan(name.value.trim(), tag.value.trim().toUpperCase());
                toast('Clan created!', 'good');
                await reload();
              } catch (err) {
                toast(err instanceof ApiError ? err.message : 'Could not create clan', 'error');
              }
            },
          },
          h('div', { class: 'field-row' }, h('label', { class: 'field' }, h('span', {}, 'Name'), name), h('label', { class: 'field narrow' }, h('span', {}, 'Tag'), tag)),
          h('button', { class: 'btn btn-primary', type: 'submit', testid: 'clan-create-submit' }, 'Create clan'),
        ),
      ),
      h(
        'section',
        { class: 'card' },
        h('h2', {}, 'Join a clan'),
        h(
          'form',
          {
            testid: 'clan-join-form',
            onsubmit: async (e: Event) => {
              e.preventDefault();
              try {
                await api.joinClan(code.value.trim());
                toast('Welcome to the clan!', 'good');
                await reload();
              } catch (err) {
                toast(err instanceof ApiError ? err.message : 'Could not join clan', 'error');
              }
            },
          },
          h('label', { class: 'field' }, h('span', {}, 'Invite code'), code),
          h('button', { class: 'btn btn-secondary', type: 'submit', testid: 'clan-join-submit' }, 'Join clan'),
        ),
      ),
    );
  }

  function render(clan: ClanInfo | null) {
    clear(body);
    screen.firstElementChild?.replaceWith(nav());
    if (!clan) {
      noClan();
      return;
    }
    const leader = clan.leader_user_id === state.user?.id;
    const offers = state.profile?.unlock_shop ?? [];
    body.append(
      h(
        'section',
        { class: 'card clan-head' },
        h('span', { class: 'clan-tag big', testid: 'clan-tag' }, `[${clan.tag}]`),
        h('h2', { testid: 'clan-name' }, clan.name),
        h('div', { class: 'points-big' }, h('small', {}, 'Clan points'), h('strong', { testid: 'clan-points' }, `★ ${clan.points}`)),
        clan.invite_code
          ? h(
              'div',
              { class: 'invite-code' },
              'Invite code: ',
              h('code', { testid: 'clan-invite-code' }, clan.invite_code),
              h(
                'button',
                {
                  class: 'btn btn-small btn-ghost',
                  testid: 'clan-copy-code',
                  onclick: async () => {
                    try {
                      await navigator.clipboard.writeText(clan.invite_code ?? '');
                      toast('Copied!', 'good');
                    } catch {
                      toast(`Code: ${clan.invite_code}`, 'info');
                    }
                  },
                },
                'Copy',
              ),
            )
          : null,
      ),
      h(
        'section',
        { class: 'card' },
        h('h2', {}, `Members (${clan.members.length}/4)`),
        h(
          'ul',
          { class: 'player-list', testid: 'clan-members' },
          ...clan.members.map((m) =>
            h(
              'li',
              { testid: `clan-member-${m.user_id}` },
              h('span', { class: 'avatar' }, m.username.slice(0, 1).toUpperCase()),
              h('strong', {}, m.username),
              m.user_id === clan.leader_user_id ? h('span', { class: 'badge' }, '👑 Leader') : null,
              m.user_id === state.user?.id ? h('span', { class: 'badge you' }, 'You') : null,
            ),
          ),
        ),
      ),
      h(
        'section',
        { class: 'card' },
        h('h2', {}, 'Clan unlocks'),
        h('p', { class: 'muted' }, leader ? 'As leader you can spend clan points on unlocks for every member in clan games.' : 'Only the clan leader can spend clan points.'),
        h(
          'div',
          { class: 'unlock-grid', testid: 'clan-unlocks' },
          ...offers.map((o) => {
            const owned = clan.unlocks.includes(o.key);
            return h(
              'div',
              { class: `unlock-card ${owned ? 'owned' : ''}`, testid: `clan-unlock-${o.key}`, 'data-owned': owned ? 'true' : 'false' },
              h('strong', {}, o.name),
              h('small', { class: 'muted' }, o.items.map(itemName).join(', ')),
              owned
                ? h('span', { class: 'badge good' }, '✓ Clan unlock')
                : leader
                  ? h(
                      'button',
                      {
                        class: 'btn btn-primary btn-small',
                        testid: `clan-unlock-${o.key}-buy`,
                        disabled: clan.points < o.cost,
                        onclick: async () => {
                          try {
                            const c = await api.clanUnlock(clan.id, o.key);
                            toast(`Clan unlocked ${o.name}!`, 'good');
                            render(c);
                          } catch (err) {
                            toast(err instanceof ApiError ? err.message : 'Could not unlock', 'error');
                          }
                        },
                      },
                      `★ ${o.cost} — Unlock`,
                    )
                  : h('span', { class: 'muted small' }, `★ ${o.cost}`),
            );
          }),
        ),
      ),
      h(
        'section',
        { class: 'card' },
        h('h2', {}, 'Clan achievements'),
        clan.completed.length
          ? h('ul', { class: 'completed-list', testid: 'clan-completed' }, ...clan.completed.map((c) => h('li', {}, '🏆 ', h('strong', {}, scenarioName(c.scenario)), ` · ${c.difficulty}`)))
          : h('p', { class: 'muted', testid: 'clan-completed' }, 'No clan scenarios completed yet.'),
      ),
      h(
        'section',
        { class: 'card danger-zone' },
        confirmLeave
          ? h(
              'div',
              { class: 'row' },
              h('span', {}, 'Really leave the clan?'),
              h(
                'button',
                {
                  class: 'btn btn-danger btn-small',
                  testid: 'clan-leave-confirm',
                  onclick: async () => {
                    try {
                      await api.leaveClan();
                      confirmLeave = false;
                      toast('You left the clan.', 'info');
                      await reload();
                    } catch (err) {
                      toast(err instanceof ApiError ? err.message : 'Could not leave', 'error');
                    }
                  },
                },
                'Yes, leave',
              ),
              h(
                'button',
                {
                  class: 'btn btn-ghost btn-small',
                  testid: 'clan-leave-cancel',
                  onclick: () => {
                    confirmLeave = false;
                    render(clan);
                  },
                },
                'Cancel',
              ),
            )
          : h(
              'button',
              {
                class: 'btn btn-ghost',
                testid: 'clan-leave',
                onclick: () => {
                  confirmLeave = true;
                  render(clan);
                },
              },
              'Leave clan',
            ),
      ),
    );
  }

  body.append(h('p', { class: 'muted' }, 'Loading clan…'));
  void reload();
  if (!state.catalog) api.catalog().then(setCatalog).catch(() => undefined);
  return () => {
    alive = false;
    screen.remove();
  };
}
