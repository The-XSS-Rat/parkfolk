import { describe, expect, it } from 'vitest';
import { MAX_TOASTS, placeToast } from './toast';

const slot = (key: string) => ({ key, count: 1 });

describe('placeToast', () => {
  it('appends while there is room', () => {
    expect(placeToast([], 'error|a')).toEqual({ evict: 0 });
    expect(placeToast([slot('error|a')], 'error|b')).toEqual({ evict: 0 });
  });
  it('merges a repeat of a visible toast', () => {
    expect(placeToast([slot('info|x'), slot('error|a')], 'error|a')).toEqual({ merge: 1 });
  });
  it('does not merge the same text of another kind', () => {
    expect(placeToast([slot('info|a')], 'error|a')).toEqual({ evict: 0 });
  });
  it('drops the oldest when full', () => {
    const full = Array.from({ length: MAX_TOASTS }, (_, i) => slot(`info|${i}`));
    expect(placeToast(full, 'info|new')).toEqual({ evict: 1 });
  });
});
