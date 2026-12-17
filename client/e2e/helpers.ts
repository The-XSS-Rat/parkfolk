import { expect, type Page } from '@playwright/test';

// Shared steps for the e2e specs. Everything goes through data-testid hooks and window.__game.

export const unique = (prefix: string) => `${prefix}${Date.now().toString(36)}${Math.floor(Math.random() * 1e4)}`;

export async function register(page: Page, username: string, password = 'parkfolk-pass-1'): Promise<void> {
  await page.goto('/');
  await page.getByTestId('auth-mode-register').click();
  await page.getByTestId('auth-username').fill(username);
  await page.getByTestId('auth-email').fill(`${username}@example.test`);
  await page.getByTestId('auth-password').fill(password);
  await page.getByTestId('auth-register').click();
  await expect(page.getByTestId('screen-lobby')).toBeVisible();
}

export interface HostOptions {
  name: string;
  mode: 'solo' | 'coop' | 'vs' | 'clan_vs';
  scenario?: string;
  difficulty?: string;
}

/** Fills the host form; returns the invite code (empty for solo, which starts at once). */
export async function hostGame(page: Page, o: HostOptions): Promise<string> {
  await page.getByTestId(`lobby-mode-${o.mode}`).click();
  await page.getByTestId(`lobby-scenario-${o.scenario ?? 'meadow'}`).click();
  await page.getByTestId(`lobby-difficulty-${o.difficulty ?? 'easy'}`).click();
  await page.getByTestId('lobby-host-name').fill(o.name);
  await page.getByTestId('lobby-host-submit').click();
  if (o.mode === 'solo') {
    await expect(page.getByTestId('screen-park')).toBeVisible();
    return '';
  }
  await expect(page.getByTestId('screen-gamelobby')).toBeVisible();
  const code = (await page.getByTestId('gamelobby-invite-code').textContent())?.trim() ?? '';
  expect(code).not.toBe('');
  return code;
}

export async function joinGame(page: Page, code: string): Promise<void> {
  await page.getByTestId('lobby-join-code').fill(code);
  await page.getByTestId('lobby-join-submit').click();
  await expect(page.getByTestId('screen-gamelobby')).toBeVisible();
}

export async function startGame(page: Page): Promise<void> {
  await page.getByTestId('game-start').click();
  await expect(page.getByTestId('screen-park')).toBeVisible();
}

export async function waitIdle(page: Page): Promise<void> {
  await page.waitForFunction(() => !!window.__game);
  await page.evaluate(() => window.__game!.waitIdle());
}

type Act = Parameters<NonNullable<Window['__game']>['run']>[0];

export async function run(page: Page, action: Act): Promise<void> {
  await page.waitForFunction(() => !!window.__game?.state().park);
  await page.evaluate((a) => window.__game!.run(a).then(() => undefined), action);
}

/**
 * A small starter park off the fixed entrance path (20,36..39):
 * path (20,35)->(20,31) and (21..25,31); carousel 3x3 at (21,28) (entrance (22,31));
 * burger stall at (24,30) (entrance (24,31)).
 */
export const STARTER_PATH: [number, number][] = [
  [20, 35], [20, 34], [20, 33], [20, 32], [20, 31],
  [21, 31], [22, 31], [23, 31], [24, 31], [25, 31],
];

export async function buildStarter(page: Page, paths: [number, number][] = STARTER_PATH, offsetX = 0): Promise<void> {
  await run(page, { type: 'build_path', kind: 'path', tiles: paths.map(([x, y]) => [x + offsetX, y] as [number, number]) });
  await run(page, { type: 'place', key: 'carousel', x: 21 + offsetX, y: 28 });
  await run(page, { type: 'place', key: 'burger_stall', x: 24 + offsetX, y: 30 });
  await waitIdle(page);
}

export async function endMonth(page: Page): Promise<void> {
  await page.getByTestId('hud-end-month').click();
}

export async function expectResults(page: Page, timeout = 90_000): Promise<number> {
  const modal = page.getByTestId('results-modal');
  await expect(modal).toBeVisible({ timeout });
  const text = (await page.getByTestId('results-guests').textContent()) ?? '';
  const guests = Number(text.replace(/[^\d]/g, ''));
  expect(guests).toBeGreaterThan(0);
  return guests;
}

export async function playReplay(page: Page): Promise<void> {
  await page.getByTestId('results-replay').click();
  await expect(page.getByTestId('replay-panel')).toBeVisible();
  await page.getByTestId('replay-play').click();
  await expect(page.getByTestId('replay-play')).toHaveAttribute('data-playing', 'true');
  const clock = page.getByTestId('replay-clock');
  const before = await clock.textContent();
  await expect.poll(async () => clock.textContent(), { timeout: 15_000 }).not.toBe(before);
}
