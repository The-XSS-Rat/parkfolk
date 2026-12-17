import { describe, expect, it } from 'vitest';
import { href, parse } from './router';

describe('router', () => {
  it('parses known routes', () => {
    expect(parse('/')).toEqual({ name: 'home' });
    expect(parse('/game/12')).toEqual({ name: 'game', id: 12 });
    expect(parse('/join/AB12CD')).toEqual({ name: 'join', code: 'AB12CD' });
    expect(parse('/profile/')).toEqual({ name: 'profile' });
    expect(parse('/clan')).toEqual({ name: 'clan' });
    expect(parse('/nope')).toEqual({ name: 'home' });
  });
  it('round-trips', () => {
    for (const r of [{ name: 'game', id: 3 }, { name: 'join', code: 'X Y' }, { name: 'profile' }] as const) {
      expect(parse(href(r))).toEqual(r);
    }
  });
});
