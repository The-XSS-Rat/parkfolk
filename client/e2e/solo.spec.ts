import { expect, test } from '@playwright/test';
import { buildStarter, endMonth, expectResults, hostGame, register, unique, waitIdle } from './helpers';

// Real server (PARKGAME_TEST_MODE=1): solo game, month results, profile unlock shop and clan page.
test('solo month, then spend points and found a clan', async ({ page }) => {
  await register(page, unique('solo'));
  await hostGame(page, { name: unique('Solo '), mode: 'solo' });
  await waitIdle(page);
  await expect(page.getByTestId('hud-goal')).toBeVisible();
  const available = await page.evaluate(() => window.__game!.state().park!.available);
  expect(available).toContain('carousel');
  expect(available).not.toContain('timber_twister');

  await buildStarter(page);
  await endMonth(page);
  await expectResults(page);
  await expect(page.getByTestId('results-points')).toBeVisible();

  // Top up points through the test endpoint, then buy an unlock from the profile page.
  const res = await page.request.post('/api/test/me/points', { data: { points: 200 } });
  expect(res.ok()).toBeTruthy();
  await page.goto('/profile');
  await expect(page.getByTestId('screen-profile')).toBeVisible();
  await page.getByTestId('profile-unlock-jungle_set-buy').click();
  await expect(page.getByTestId('profile-unlock-jungle_set')).toHaveAttribute('data-owned', 'true');

  await page.goto('/clan');
  await expect(page.getByTestId('screen-clan')).toBeVisible();
  const tag = `T${Math.floor(Math.random() * 900 + 100)}`;
  await page.getByTestId('clan-create-name').fill(unique('Crew '));
  await page.getByTestId('clan-create-tag').fill(tag);
  await page.getByTestId('clan-create-submit').click();
  await expect(page.getByTestId('clan-tag')).toContainText(tag);
  await expect(page.getByTestId('clan-invite-code')).not.toBeEmpty();
});
