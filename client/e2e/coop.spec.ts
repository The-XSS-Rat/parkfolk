import { expect, test } from '@playwright/test';
import { buildStarter, hostGame, joinGame, register, run, startGame, unique, waitIdle } from './helpers';

// Against the real server: in co-op both players edit one shared park.
test("both co-op players' actions land in the same park", async ({ browser }) => {
  const ctxA = await browser.newContext();
  const ctxB = await browser.newContext();
  const a = await ctxA.newPage();
  const b = await ctxB.newPage();

  await register(a, unique('cara'));
  await register(b, unique('dex'));
  const code = await hostGame(a, { name: unique('Team '), mode: 'coop', scenario: 'meadow', difficulty: 'easy' });
  await joinGame(b, code);
  await expect(a.getByTestId('gamelobby-players').locator('[data-testid^="gamelobby-player-"]')).toHaveCount(2, { timeout: 20_000 });
  await startGame(a);
  await b.reload();
  await expect(b.getByTestId('screen-park')).toBeVisible();

  await buildStarter(a);
  await run(b, { type: 'place', key: 'drink_stall', x: 25, y: 30 });
  await waitIdle(b);

  // A reloads and must see B's stall next to its own carousel + burger stall.
  await a.reload();
  await waitIdle(a);
  const parkA = await a.evaluate(() => window.__game!.state().park!);
  const parkB = await b.evaluate(() => window.__game!.state().park!);
  expect(parkA.park_id).toBe(parkB.park_id);
  expect(parkA.objects.map((o) => o.key).sort()).toEqual(['burger_stall', 'carousel', 'drink_stall']);
  await ctxA.close();
  await ctxB.close();
});
