import { expect, test } from '@playwright/test';
import { buildStarter, endMonth, expectResults, hostGame, joinGame, playReplay, register, startGame, unique, waitIdle } from './helpers';

// Against the real server: two players, VS mode, one full month.
test('two players play one VS month and watch the replay', async ({ browser }) => {
  const ctxA = await browser.newContext();
  const ctxB = await browser.newContext();
  const a = await ctxA.newPage();
  const b = await ctxB.newPage();

  await register(a, unique('ana'));
  await register(b, unique('bo'));

  const code = await hostGame(a, { name: unique('Duel '), mode: 'vs', scenario: 'meadow', difficulty: 'easy' });
  await joinGame(b, code);
  await expect(a.getByTestId('gamelobby-players').locator('[data-testid^="gamelobby-player-"]')).toHaveCount(2, { timeout: 20_000 });

  await startGame(a);
  await b.reload();
  await expect(b.getByTestId('screen-park')).toBeVisible();

  await buildStarter(a);
  await buildStarter(b);
  for (const p of [a, b]) {
    const park = await p.evaluate(() => window.__game!.state().park!);
    expect(park.objects.map((o) => o.key).sort()).toEqual(['burger_stall', 'carousel']);
  }

  await endMonth(a);
  await endMonth(b);

  await expectResults(a);
  await expectResults(b);

  await playReplay(a);
  await waitIdle(a);
  await ctxA.close();
  await ctxB.close();
});
