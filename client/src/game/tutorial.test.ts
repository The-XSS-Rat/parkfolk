import { describe, expect, it } from 'vitest';
import type { CatalogItem, GameDetail, ParkState } from '../api';
import { currentStep, tutorialSteps } from './tutorial';

const items: Record<string, Partial<CatalogItem>> = { carousel: { kind: 'ride' }, burger_stall: { kind: 'shop' } };
const item = (k: string) => items[k] as CatalogItem | undefined;

function park(paths: number, objects: string[], handyman = 0): ParkState {
  const p = new Array(1600).fill(0);
  for (let i = 0; i < paths; i++) p[i] = 1;
  return {
    paths: p, objects: objects.map((key, i) => ({ id: `o${i}`, key, x: 0, y: 0, price: 1 })),
    staff: { handyman },
  } as unknown as ParkState;
}

describe('tutorial steps', () => {
  it('starts on the path step for a fresh park', () => {
    expect(currentStep(tutorialSteps(park(4, []), null, item))).toBe(0);
  });
  it('advances as the park grows', () => {
    const steps = tutorialSteps(park(20, ['carousel', 'burger_stall'], 1), null, item);
    expect(steps.map((s) => s.done)).toEqual([true, true, true, true, false]);
    expect(currentStep(steps)).toBe(4);
  });
  it('finishes once a month has been played', () => {
    const g = { last_result_month: 1 } as GameDetail;
    expect(currentStep(tutorialSteps(park(20, ['carousel', 'burger_stall'], 1), g, item))).toBe(5);
  });
});
