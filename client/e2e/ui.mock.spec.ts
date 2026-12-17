import { expect, test } from '@playwright/test';
import { MockBackend } from './mock/backend';
import { buildStarter, endMonth, expectResults, hostGame, joinGame, playReplay, register, run, startGame, waitIdle } from './helpers';

// UI tests against an in-memory mock of the API (no Python server needed). Run with
//   npm run dev   then   npx playwright test --project=mock

test('VS month end-to-end on the mock backend', async ({ browser }) => {
  const backend = new MockBackend();
  const ctxA = await browser.newContext();
  const ctxB = await browser.newContext();
  await backend.attach(ctxA);
  await backend.attach(ctxB);
  const a = await ctxA.newPage();
  const b = await ctxB.newPage();

  await register(a, 'ana');
  await register(b, 'bo');
  const code = await hostGame(a, { name: 'Duel', mode: 'vs' });
  await joinGame(b, code);
  await startGame(a);
  await b.reload();
  await expect(b.getByTestId('screen-park')).toBeVisible();

  await buildStarter(a);
  await buildStarter(b);
  await expect(a.getByTestId('hud-money')).toContainText('$');

  // A rejected action surfaces as a toast and leaves the park unchanged.
  const before = await a.evaluate(() => window.__game!.state().park!.objects.length);
  await a.evaluate(() => window.__game!.run({ type: 'place', key: 'carousel', x: 21, y: 28 }).catch(() => undefined));
  await expect(a.getByTestId('toast-error')).toBeVisible();
  expect(await a.evaluate(() => window.__game!.state().park!.objects.length)).toBe(before);

  await endMonth(a);
  await endMonth(b);
  await expectResults(a, 20_000);
  await expectResults(b, 20_000);
  await expect(a.getByTestId('results-leaderboard')).toBeVisible();
  await playReplay(a);
  await waitIdle(a);
  await ctxA.close();
  await ctxB.close();
});

test('solo starts at once; profile and clan pages work', async ({ page }) => {
  const backend = new MockBackend();
  await backend.attach(page.context());
  await register(page, 'sol');
  await hostGame(page, { name: 'Just me', mode: 'solo' });
  await waitIdle(page);
  await expect(page.getByTestId('hud-goal')).toBeVisible();
  // Locked items are dimmed in the palette and cannot be placed.
  const st = await page.evaluate(() => window.__game!.state().park!.available);
  expect(st).not.toContain('timber_twister');
  await run(page, { type: 'set_price', target: 'park', price: 12 });

  await page.goto('/profile');
  await expect(page.getByTestId('screen-profile')).toBeVisible();
  await expect(page.getByTestId('profile-points')).toContainText('0');

  await page.goto('/clan');
  await expect(page.getByTestId('screen-clan')).toBeVisible();
  await page.getByTestId('clan-create-name').fill('Coaster Crew');
  await page.getByTestId('clan-create-tag').fill('CC');
  await page.getByTestId('clan-create-submit').click();
  await expect(page.getByTestId('clan-tag')).toContainText('CC');
  await expect(page.getByTestId('clan-invite-code')).not.toBeEmpty();
});

test('co-op players share one park on the mock backend', async ({ browser }) => {
  const backend = new MockBackend();
  const ctxA = await browser.newContext();
  const ctxB = await browser.newContext();
  await backend.attach(ctxA);
  await backend.attach(ctxB);
  const a = await ctxA.newPage();
  const b = await ctxB.newPage();
  await register(a, 'cara');
  await register(b, 'dex');
  const code = await hostGame(a, { name: 'Team', mode: 'coop' });
  await joinGame(b, code);
  await startGame(a);
  await b.reload();
  await buildStarter(a);
  await run(b, { type: 'place', key: 'drink_stall', x: 25, y: 30 });
  await a.reload();
  await waitIdle(a);
  const keys = await a.evaluate(() => window.__game!.state().park!.objects.map((o) => o.key).sort());
  expect(keys).toEqual(['burger_stall', 'carousel', 'drink_stall']);
  await ctxA.close();
  await ctxB.close();
});
