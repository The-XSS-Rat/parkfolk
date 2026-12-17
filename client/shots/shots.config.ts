import { defineConfig } from '@playwright/test';

// Takes the README screenshots against a running server in test mode:
//   PARKGAME_TEST_MODE=1 PARKGAME_SIM_DAYS=2 python run.py   (client built with VITE_TEST_API=1)
//   E2E_BASE_URL=http://127.0.0.1:8000 npx playwright test -c shots/shots.config.ts
export default defineConfig({
  testDir: '.',
  timeout: 180_000,
  workers: 1,
  reporter: 'list',
  use: {
    baseURL: process.env.E2E_BASE_URL ?? 'http://127.0.0.1:8000',
    viewport: { width: 1440, height: 900 },
    channel: process.env.E2E_CHANNEL || undefined,
  },
});
