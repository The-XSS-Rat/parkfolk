// Minimal history-API router. Routes: /, /game/{id}, /join/{code}, /profile, /clan.

export type Route =
  | { name: 'home' }
  | { name: 'game'; id: number }
  | { name: 'join'; code: string }
  | { name: 'profile' }
  | { name: 'clan' };

export function parse(path: string): Route {
  const parts = path.replace(/\/+$/, '').split('/').filter(Boolean);
  if (parts[0] === 'game' && parts[1] && /^\d+$/.test(parts[1])) return { name: 'game', id: Number(parts[1]) };
  if (parts[0] === 'join' && parts[1]) return { name: 'join', code: decodeURIComponent(parts[1]) };
  if (parts[0] === 'profile') return { name: 'profile' };
  if (parts[0] === 'clan') return { name: 'clan' };
  return { name: 'home' };
}

export function href(r: Route): string {
  switch (r.name) {
    case 'game':
      return `/game/${r.id}`;
    case 'join':
      return `/join/${encodeURIComponent(r.code)}`;
    case 'profile':
      return '/profile';
    case 'clan':
      return '/clan';
    default:
      return '/';
  }
}

let handler: ((r: Route) => void) | null = null;

export function startRouter(fn: (r: Route) => void): void {
  handler = fn;
  window.addEventListener('popstate', () => handler?.(parse(location.pathname)));
  fn(parse(location.pathname));
}

export function go(r: Route, replace = false): void {
  const url = href(r);
  if (url !== location.pathname) {
    if (replace) history.replaceState(null, '', url);
    else history.pushState(null, '', url);
  }
  handler?.(r);
}

export function current(): Route {
  return parse(location.pathname);
}
