import { ApiError } from '../api';
import { startGame } from '../game/session';
import { MODE_LABEL, on, state } from '../game/state';
import { go } from '../router';
import { clear, goalLabel, goalValue, h } from './dom';
import { toast } from './toast';

// Waiting room before the host starts the game: invite link, players, Start.

export function inviteUrl(code: string): string {
  return `${location.origin}/join/${encodeURIComponent(code)}`;
}

export function mountGameLobby(root: HTMLElement, nav: HTMLElement): () => void {
  const body = h('main', { class: 'gamelobby' });
  const screen = h('div', { class: 'screen gamelobby-screen', testid: 'screen-gamelobby' }, nav, body);

  function render() {
    const g = state.game;
    clear(body);
    if (!g) return;
    const meIsHost = g.players.find((p) => p.id === g.me)?.is_host ?? false;
    const link = inviteUrl(g.invite_code);
    const parkOf = (parkId: number) => g.parks.find((p) => p.id === parkId);
    body.append(
      h(
        'section',
        { class: 'card gamelobby-card' },
        h('div', { class: 'card-head' }, h('span', { class: 'badge mode', testid: 'gamelobby-mode' }, MODE_LABEL[g.mode] ?? g.mode), h('h2', { testid: 'gamelobby-name' }, g.name)),
        h(
          'p',
          { class: 'scenario-line', testid: 'gamelobby-scenario' },
          `${g.scenario_name || g.scenario} · ${cap(g.difficulty)} · 🎯 ${goalLabel(g.goal?.metric ?? 'park_value')} ${goalValue(g.goal?.metric ?? 'park_value', g.goal?.target ?? 0)} · ${g.max_months} months`,
        ),
        h(
          'div',
          { class: 'invite' },
          h('span', { class: 'muted' }, 'Invite friends with this link'),
          h(
            'div',
            { class: 'invite-row' },
            h('input', { readonly: true, value: link, testid: 'gamelobby-invite-link', onfocus: (e: Event) => (e.target as HTMLInputElement).select() }),
            h(
              'button',
              {
                class: 'btn btn-secondary',
                testid: 'gamelobby-copy',
                onclick: async () => {
                  try {
                    await navigator.clipboard.writeText(link);
                    toast('Invite link copied!', 'good');
                  } catch {
                    toast(`Copy this link: ${link}`, 'info', 8000);
                  }
                },
              },
              'Copy',
            ),
          ),
          h('div', { class: 'invite-code' }, 'Code: ', h('code', { testid: 'gamelobby-invite-code' }, g.invite_code)),
          g.mode === 'clan_vs' ? h('p', { class: 'muted small' }, 'Clan VS: players join their clan’s team (up to 4 clans × 4 members).') : null,
        ),
        h('h3', {}, `Players (${g.players.length})`),
        h(
          'ul',
          { class: 'player-list', testid: 'gamelobby-players' },
          ...g.players.map((p) => {
            const park = parkOf(p.park_id);
            return h(
              'li',
              { testid: `gamelobby-player-${p.id}` },
              h('span', { class: 'avatar' }, p.username.slice(0, 1).toUpperCase()),
              h('strong', {}, p.username),
              p.is_host ? h('span', { class: 'badge' }, 'Host') : null,
              p.id === g.me ? h('span', { class: 'badge you' }, 'You') : null,
              park?.clan_tag ? h('span', { class: 'clan-tag' }, `[${park.clan_tag}]`) : null,
              g.mode !== 'coop' && park ? h('span', { class: 'muted' }, park.name) : null,
            );
          }),
        ),
        meIsHost
          ? h(
              'button',
              {
                class: 'btn btn-primary btn-big',
                testid: 'game-start',
                onclick: async (e: Event) => {
                  const b = e.currentTarget as HTMLButtonElement;
                  b.disabled = true;
                  try {
                    await startGame();
                  } catch (err) {
                    toast(err instanceof ApiError ? err.message : 'Could not start', 'error');
                  } finally {
                    b.disabled = false;
                  }
                },
              },
              'Open the gates! (Start)',
            )
          : h('p', { class: 'waiting', testid: 'gamelobby-waiting' }, 'Waiting for the host to start…'),
        h('button', { class: 'btn btn-ghost', testid: 'gamelobby-back', onclick: () => go({ name: 'home' }) }, '← All games'),
      ),
    );
  }

  render();
  root.append(screen);
  const off = on('game', render);
  return () => {
    off();
    screen.remove();
  };
}

function cap(s: string): string {
  return s ? s[0].toUpperCase() + s.slice(1) : s;
}
