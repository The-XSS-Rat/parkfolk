// Tiny DOM helpers (no framework).

type Child = Node | string | number | null | undefined | false;
type Attrs = Record<string, string | number | boolean | null | undefined | EventListener>;

export function h<K extends keyof HTMLElementTagNameMap>(
  tag: K,
  attrs: Attrs = {},
  ...children: (Child | Child[])[]
): HTMLElementTagNameMap[K] {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v === null || v === undefined || v === false) continue;
    if (k.startsWith('on') && typeof v === 'function') {
      el.addEventListener(k.slice(2).toLowerCase(), v as EventListener);
    } else if (k === 'testid') {
      el.setAttribute('data-testid', String(v));
    } else if (k === 'class') {
      el.className = String(v);
    } else if (k === 'value' && 'value' in el) {
      (el as unknown as HTMLInputElement).value = String(v);
    } else if (v === true) {
      el.setAttribute(k, '');
    } else {
      el.setAttribute(k, String(v));
    }
  }
  append(el, children);
  return el;
}

export function append(el: Element, children: (Child | Child[])[]): void {
  for (const c of children.flat()) {
    if (c === null || c === undefined || c === false) continue;
    el.append(c instanceof Node ? c : document.createTextNode(String(c)));
  }
}

export function clear(el: Element): void {
  while (el.firstChild) el.removeChild(el.firstChild);
}

/** Compact money: $950, $1.2k, $640k, $1.25M. */
export function money(n: number): string {
  const sign = n < 0 ? '−' : '';
  const a = Math.abs(Math.round(n));
  let body: string;
  if (a >= 1_000_000) body = `${trimZeros((a / 1_000_000).toFixed(a >= 9_995_000 ? 1 : 2))}M`;
  else if (a >= 10_000) body = `${Math.round(a / 1000)}k`;
  else if (a >= 1_000) body = `${trimZeros((a / 1000).toFixed(1))}k`;
  else body = String(a);
  return `${sign}$${body}`;
}

function trimZeros(s: string): string {
  if (!s.includes('.')) return s;
  let out = s;
  while (out.endsWith('0')) out = out.slice(0, -1);
  if (out.endsWith('.')) out = out.slice(0, -1);
  return out;
}

/** Full-precision money, for tooltips. */
export function moneyExact(n: number): string {
  const sign = n < 0 ? '−' : '';
  return `${sign}$${Math.abs(Math.round(n)).toLocaleString('en-US')}`;
}

export function num(n: number): string {
  return Math.round(n).toLocaleString('en-US');
}

export function testid(el: Element, id: string): void {
  el.setAttribute('data-testid', id);
}

/** Calendar: month 1 is April. */
const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
export function calendarMonth(month: number): { name: string; season: string; icon: string } {
  const m = (3 + Math.max(1, month) - 1) % 12;
  const season = m >= 2 && m <= 4 ? 'Spring' : m >= 5 && m <= 7 ? 'Summer' : m >= 8 && m <= 10 ? 'Autumn' : 'Winter';
  const icon = { Spring: '🌷', Summer: '☀️', Autumn: '🍂', Winter: '❄️' }[season];
  return { name: MONTHS[m], season, icon };
}

export function goalLabel(metric: string): string {
  return metric === 'park_value' ? 'Park value' : metric === 'guests' ? 'Guests in one month' : metric === 'rating' ? 'Park rating' : metric;
}

export function goalValue(metric: string, v: number): string {
  return metric === 'park_value' ? money(v) : num(v);
}
