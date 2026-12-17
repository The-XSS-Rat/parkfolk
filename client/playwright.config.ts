import { defineConfig, devices } from '@playwright/test';

// The server is NOT started from here. Run it yourself, e.g.
//   PARKGAME_TEST_MODE=1 python run.py      (serves the built client on :8000)
//   E2E_BASE_URL=http://127.0.0.1:8000 npx playwright test --project=server
// or run `npm run dev` (vite on :5173, proxying /api to :8000) and use the default URL.
// The `mock` project needs only `npm run dev`: it answers /api itself (e2e/mock/backend.ts).
// E2E_CHANNEL=chrome uses the installed Google Chrome instead of Playwright's bundled Chromium.
const chrome = { ...devices['Desktop Chrome'], viewport: { width: 1440, height: 900 }, channel: process.env.E2E_CHANNEL || undefined };

export default defineConfig({
  testDir: './e2e',
  timeout: 120_000,
  expect: { timeout: 15_000 },
  fullyParallel: false,
  workers: 1,
  retries: 0,
  reporter: [['list'], ['html', { open: 'never' }]],
  use: {
    baseURL: process.env.E2E_BASE_URL ?? 'http://127.0.0.1:5173',
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
    viewport: { width: 1440, height: 900 },
  },
  projects: [
    { name: 'server', testIgnore: /.*\.mock\.spec\.ts/, use: chrome },
    { name: 'mock', testMatch: /.*\.mock\.spec\.ts/, use: chrome },
  ],
});
