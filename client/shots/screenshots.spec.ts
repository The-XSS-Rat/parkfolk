import { expect, test, type Page } from '@playwright/test';
import { endMonth, expectResults, hostGame, register, unique, waitIdle } from '../e2e/helpers';

const OUT = '../docs/screenshots';

type Act = Parameters<NonNullable<Window['__game']>['run']>[0];

/** Runs an action, ignoring rejections (decorations may land on taken tiles). */
async function tryRun(page: Page, a: Act): Promise<boolean> {
  return page.evaluate((x) => window.__game!.run(x).then(() => true, () => false), a);
}

function line(x0: number, y0: number, x1: number, y1: number): [number, number][] {
  const out: [number, number][] = [];
  for (let x = Math.min(x0, x1); x <= Math.max(x0, x1); x++)
    for (let y = Math.min(y0, y1); y <= Math.max(y0, y1); y++) out.push([x, y]);
  return out;
}

test('README screenshots', async ({ page }) => {
  await register(page, unique('shots'));
  await page.screenshot({ path: `${OUT}/lobby.png` });
  await hostGame(page, { name: 'Sunny Acres', mode: 'solo' });
  await waitIdle(page);

  // Spine from the entrance, a cross avenue, and a loop.
  await tryRun(page, { type: 'build_path', kind: 'path', tiles: line(20, 20, 20, 35) });
  await tryRun(page, { type: 'build_path', kind: 'path', tiles: line(12, 28, 28, 28) });
  await tryRun(page, { type: 'build_path', kind: 'path', tiles: line(12, 20, 28, 20) });
  await tryRun(page, { type: 'build_path', kind: 'path', tiles: line(12, 20, 12, 28) });
  await tryRun(page, { type: 'build_path', kind: 'path', tiles: line(28, 20, 28, 28) });
  await tryRun(page, { type: 'place', key: 'carousel', x: 13, y: 25 });
  await tryRun(page, { type: 'place', key: 'spin_cups', x: 23, y: 25 });
  await tryRun(page, { type: 'place', key: 'sky_wheel', x: 15, y: 16 });
  for (const [k, x] of [['burger_stall', 21], ['drink_stall', 22], ['ice_cream', 18], ['toilets', 19]] as const)
    await tryRun(page, { type: 'place', key: k, x, y: 27 });
  await tryRun(page, { type: 'place', key: 'souvenir', x: 21, y: 19 });
  // Scenery along the paths.
  for (let x = 13; x <= 27; x += 2) {
    await tryRun(page, { type: 'place', key: 'flower_bed', x, y: 29 });
    await tryRun(page, { type: 'place', key: 'lamp_post', x: x + 1, y: 29 });
  }
  for (let y = 21; y <= 35; y += 2) {
    await tryRun(page, { type: 'place', key: 'oak_tree', x: 11, y: Math.min(y, 27) });
    await tryRun(page, { type: 'place', key: 'oak_tree', x: 29, y: Math.min(y, 27) });
    await tryRun(page, { type: 'place', key: 'bench', x: 21, y });
  }
  for (let x = 13; x <= 27; x += 3) await tryRun(page, { type: 'place', key: 'oak_tree', x, y: 21 });
  await waitIdle(page);
  await page.waitForTimeout(4500); // let the "already there" toasts fade
  await page.screenshot({ path: `${OUT}/park.png` });

  await endMonth(page);
  await expectResults(page);
  await page.waitForTimeout(4500);
  await page.screenshot({ path: `${OUT}/results.png` });

  await page.getByTestId('results-replay').click();
  await expect(page.getByTestId('replay-panel')).toBeVisible();
  await page.getByTestId('replay-speed-16').click().catch(() => undefined);
  const play = page.getByTestId('replay-play');
  if ((await play.getAttribute('data-playing')) !== 'true') await play.click();
  await page.waitForTimeout(6000);
  await page.screenshot({ path: `${OUT}/replay.png` });
});
