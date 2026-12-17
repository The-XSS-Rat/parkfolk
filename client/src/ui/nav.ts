import { api } from '../api';
import { go } from '../router';
import { state } from '../game/state';
import { h } from './dom';

// Top navigation bar for the out-of-game screens.

export function navBar(active: 'home' | 'profile' | 'clan', onLogout: () => void): HTMLElement {
  const link = (name: 'home' | 'profile' | 'clan', label: string) =>
    h(
      'button',
      { class: `nav-link ${active === name ? 'active' : ''}`, testid: `nav-${name}`, onclick: () => go({ name }) },
      label,
    );
  return h(
    'header',
    { class: 'topbar' },
    h('div', { class: 'logo small', onclick: () => go({ name: 'home' }) }, h('span', { class: 'logo-mark' }, '🎠'), h('span', {}, 'Parkfolk')),
    h('nav', { class: 'nav' }, link('home', 'Games'), link('profile', 'Profile'), link('clan', 'Clan')),
    h(
      'div',
      { class: 'nav-user' },
      state.profile ? h('span', { class: 'pill points', testid: 'nav-points', title: 'Your points' }, `★ ${state.profile.points}`) : null,
      h('span', { class: 'nav-username', testid: 'nav-username' }, state.user?.username ?? ''),
      h(
        'button',
        {
          class: 'btn btn-small btn-ghost',
          testid: 'nav-logout',
          onclick: async () => {
            await api.logout().catch(() => undefined);
            onLogout();
          },
        },
        'Log out',
      ),
    ),
  );
}
