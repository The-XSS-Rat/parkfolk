import { h } from './dom';

export type ToastKind = 'info' | 'warn' | 'error' | 'good';

/** Most toasts on screen at once; the oldest go first. */
export const MAX_TOASTS = 4;

export interface ToastSlot {
  key: string;
  count: number;
}

/**
 * Where a new toast goes: merged into a visible one with the same kind and text (its counter goes up),
 * or appended, dropping the oldest when the stack is full. Pure, so it is unit-tested.
 */
export function placeToast(slots: readonly ToastSlot[], key: string, max = MAX_TOASTS):
  { merge: number } | { evict: number } {
  const i = slots.findIndex((s) => s.key === key);
  if (i >= 0) return { merge: i };
  return { evict: Math.max(0, slots.length + 1 - max) };
}

interface Live extends ToastSlot {
  el: HTMLElement;
  timer: ReturnType<typeof setTimeout>;
}

let host: HTMLElement | null = null;
const live: Live[] = [];

function dismiss(t: Live): void {
  clearTimeout(t.timer);
  const i = live.indexOf(t);
  if (i >= 0) live.splice(i, 1);
  t.el.classList.remove('show');
  setTimeout(() => t.el.remove(), 300);
}

export function toast(message: string, kind: ToastKind = 'info', ms = 4000): void {
  if (!host) {
    host = h('div', { class: 'toasts', testid: 'toasts', 'aria-live': 'polite' });
    document.body.append(host);
  }
  const key = `${kind}|${message}`;
  const where = placeToast(live, key);
  if ('merge' in where) {
    const t = live[where.merge];
    t.count += 1;
    t.el.textContent = `${message} ×${t.count}`;
    t.el.dataset.count = String(t.count);
    clearTimeout(t.timer);
    t.timer = setTimeout(() => dismiss(t), ms);
    return;
  }
  for (const old of live.slice(0, where.evict)) dismiss(old);
  const el = h('div', { class: `toast toast-${kind}`, testid: `toast-${kind}`, role: 'status' }, message);
  host.append(el);
  requestAnimationFrame(() => el.classList.add('show'));
  const t: Live = { key, count: 1, el, timer: setTimeout(() => dismiss(t), ms) };
  live.push(t);
}
