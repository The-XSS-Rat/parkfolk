import '@fontsource/fredoka/latin-500.css';
import '@fontsource/fredoka/latin-600.css';
import '@fontsource/nunito/latin-400.css';
import '@fontsource/nunito/latin-700.css';
import './styles.css';
import { api, ApiError, type User } from './api';
import { closeGame, loadProfile, openGame } from './game/session';
import { on, set, state } from './game/state';
import { current, go, startRouter, type Route } from './router';
import { installTestApi } from './testapi';
import { mountAuth } from './ui/auth';
import { mountClan } from './ui/clan';
import { h } from './ui/dom';
import { mountGameLobby } from './ui/gamelobby';
import { mountLobby } from './ui/lobby';
import { navBar } from './ui/nav';
import { mountParkView } from './ui/parkview';
import { mountProfile } from './ui/profile';
import { toast } from './ui/toast';

// App bootstrap + screen switching.

const PENDING_JOIN = 'parkfolk:pending-join';
const root = document.getElementById('app') ?? document.body.appendChild(h('div', { id: 'app' }));

let unmount: (() => void) | null = null;
let routeSeq = 0;
let gameScreen: 'lobby' | 'park' | null = null;
let routerStarted = false;

function show(mount: () => () => void): void {
  unmount?.();
  unmount = mount();
}

function logout(): void {
  closeGame();
  gameScreen = null;
  set('user', null);
  set('profile', null);
  history.replaceState(null, '', '/');
  showAuth();
}

const nav = (active: 'home' | 'profile' | 'clan') => navBar(active, logout);

function showAuth(notice = ''): void {
  gameScreen = null;
  show(() => mountAuth(root, onAuthed, notice));
}

function onAuthed(u: User): void {
  set('user', u);
  void loadProfile();
  if (!routerStarted) {
    routerStarted = true;
    startRouter(route);
  } else route(current());
}

function mountGameScreen(): void {
  const g = state.game;
  if (!g) return;
  const want = g.status === 'lobby' ? 'lobby' : 'park';
  if (want === gameScreen) return;
  gameScreen = want;
  show(() => (want === 'lobby' ? mountGameLobby(root, nav('home')) : mountParkView(root)));
}

// A game leaving the lobby (host pressed Start, seen via WS/poll) swaps to the park view.
on('game', () => {
  if (gameScreen && state.game) mountGameScreen();
});

async function route(r: Route): Promise<void> {
  const seq = ++routeSeq;
  if (!state.user) {
    if (r.name === 'join') sessionStorage.setItem(PENDING_JOIN, r.code);
    showAuth(r.name === 'join' ? 'Log in or create an account to join the game.' : '');
    return;
  }
  if (r.name !== 'game') {
    closeGame();
    gameScreen = null;
  }
  switch (r.name) {
    case 'home': {
      const pending = sessionStorage.getItem(PENDING_JOIN);
      if (pending) {
        sessionStorage.removeItem(PENDING_JOIN);
        return route({ name: 'join', code: pending });
      }
      show(() => mountLobby(root, nav('home')));
      return;
    }
    case 'profile':
      show(() => mountProfile(root, () => nav('profile')));
      return;
    case 'clan':
      show(() => mountClan(root, () => nav('clan')));
      return;
    case 'join': {
      sessionStorage.removeItem(PENDING_JOIN);
      show(() => loadingScreen('Joining the game…'));
      try {
        const g = await api.join(r.code);
        if (seq === routeSeq) go({ name: 'game', id: g.id }, true);
      } catch (e) {
        if (seq !== routeSeq) return;
        // Already a member? The server may refuse; fall back to the lobby with a message.
        toast(e instanceof ApiError ? e.message : 'Could not join that game', 'error');
        go({ name: 'home' }, true);
      }
      return;
    }
    case 'game': {
      if (state.game?.id === r.id && gameScreen) return;
      gameScreen = null;
      show(() => loadingScreen('Opening the park gates…'));
      try {
        await openGame(r.id);
        if (seq !== routeSeq) return;
        mountGameScreen();
      } catch (e) {
        if (seq !== routeSeq) return;
        toast(e instanceof ApiError ? e.message : 'Could not open that game', 'error');
        go({ name: 'home' }, true);
      }
      return;
    }
  }
}

function loadingScreen(text: string): () => void {
  const el = h('div', { class: 'screen loading-screen', testid: 'screen-loading' }, h('div', { class: 'loader' }, h('span', { class: 'logo-mark spin' }, '🎠'), h('p', {}, text)));
  root.append(el);
  return () => el.remove();
}

async function boot(): Promise<void> {
  installTestApi();
  show(() => loadingScreen('Loading…'));
  try {
    onAuthed(await api.me());
  } catch (e) {
    if (e instanceof ApiError && e.status !== 401) toast(`Server unreachable (${e.message})`, 'error', 8000);
    const r = current();
    if (r.name === 'join') sessionStorage.setItem(PENDING_JOIN, r.code);
    showAuth(r.name === 'join' ? 'Log in or create an account to join the game.' : '');
  }
}

void boot();
