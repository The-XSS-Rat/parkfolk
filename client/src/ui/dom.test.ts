import { describe, expect, it } from 'vitest';
import { money } from './dom';

describe('money', () => {
  it('formats compactly', () => {
    expect(money(950)).toBe('$950');
    expect(money(1200)).toBe('$1.2k');
    expect(money(12_500)).toBe('$13k');
    expect(money(600_000)).toBe('$600k');
    expect(money(640_000)).toBe('$640k');
    expect(money(1_000_000)).toBe('$1M');
    expect(money(1_200_000)).toBe('$1.2M');
    expect(money(1_250_000)).toBe('$1.25M');
    expect(money(15_000_000)).toBe('$15M');
    expect(money(-3400)).toBe('−$3.4k');
    expect(money(0)).toBe('$0');
  });
});
