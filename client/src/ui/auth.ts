import { api, ApiError, type User } from '../api';
import { h } from './dom';

// Login / register screen.

export function mountAuth(root: HTMLElement, onAuthed: (u: User) => void, notice = ''): () => void {
  let mode: 'login' | 'register' = 'login';
  const username = h('input', { testid: 'auth-username', name: 'username', autocomplete: 'username', placeholder: 'Your park name tag', required: true, maxlength: 24 });
  const email = h('input', { testid: 'auth-email', name: 'email', type: 'email', autocomplete: 'email', placeholder: 'you@example.com' });
  const password = h('input', { testid: 'auth-password', name: 'password', type: 'password', autocomplete: 'current-password', placeholder: '••••••••', required: true });
  const error = h('div', { class: 'form-error', testid: 'auth-error', role: 'alert' });
  const emailRow = h('label', { class: 'field' }, h('span', {}, 'Email'), email);
  const submit = h('button', { class: 'btn btn-primary btn-big', type: 'submit', testid: 'auth-submit' }, 'Log in');
  const tabLogin = h('button', { type: 'button', class: 'tab active', testid: 'auth-mode-login', onclick: () => setMode('login') }, 'Log in');
  const tabRegister = h('button', { type: 'button', class: 'tab', testid: 'auth-mode-register', onclick: () => setMode('register') }, 'New player');

  // Explicit buttons for each action, so scripts can do either without toggling first.
  const loginBtn = h('button', { type: 'button', class: 'btn btn-ghost', testid: 'auth-login', onclick: () => void doAuth('login') }, 'Log in');
  const registerBtn = h('button', { type: 'button', class: 'btn btn-ghost', testid: 'auth-register', onclick: () => void doAuth('register') }, 'Create account');

  function setMode(m: 'login' | 'register') {
    mode = m;
    tabLogin.classList.toggle('active', m === 'login');
    tabRegister.classList.toggle('active', m === 'register');
    emailRow.classList.toggle('collapsed', m === 'login');
    submit.textContent = m === 'login' ? 'Log in' : 'Create my account';
    password.autocomplete = m === 'login' ? 'current-password' : 'new-password';
    error.textContent = '';
  }

  async function doAuth(m: 'login' | 'register') {
    error.textContent = '';
    const u = username.value.trim();
    if (!u || !password.value) {
      error.textContent = 'Enter a username and password.';
      return;
    }
    if (m === 'register' && !email.value.trim()) {
      setMode('register');
      error.textContent = 'Enter an email address to create an account.';
      email.focus();
      return;
    }
    submit.disabled = loginBtn.disabled = registerBtn.disabled = true;
    try {
      const user = m === 'login' ? await api.login(u, password.value) : await api.register(u, email.value.trim(), password.value);
      onAuthed(user);
    } catch (e) {
      error.textContent = e instanceof ApiError ? e.message : 'Something went wrong.';
    } finally {
      submit.disabled = loginBtn.disabled = registerBtn.disabled = false;
    }
  }

  const form = h(
    'form',
    {
      class: 'card auth-card',
      testid: 'auth-form',
      onsubmit: (e: Event) => {
        e.preventDefault();
        void doAuth(mode);
      },
    },
    h('div', { class: 'tabs' }, tabLogin, tabRegister),
    notice ? h('p', { class: 'notice', testid: 'auth-notice' }, notice) : null,
    h('label', { class: 'field' }, h('span', {}, 'Username'), username),
    emailRow,
    h('label', { class: 'field' }, h('span', {}, 'Password'), password),
    error,
    submit,
    h('div', { class: 'auth-alt' }, loginBtn, registerBtn),
  );

  const screen = h(
    'div',
    { class: 'screen auth-screen', testid: 'screen-auth' },
    h(
      'div',
      { class: 'hero' },
      h('div', { class: 'logo' }, h('span', { class: 'logo-mark' }, '🎠'), h('span', {}, 'Parkfolk')),
      h('p', { class: 'tagline' }, 'Build a theme park with friends — one month per turn.'),
    ),
    form,
  );
  setMode('login');
  root.append(screen);
  username.focus();
  return () => screen.remove();
}
