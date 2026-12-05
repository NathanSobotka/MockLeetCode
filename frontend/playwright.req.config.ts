// Black-box requirement tests in the browser (docs/SPECIFICATION.md; report: docs/BLACKBOX-REPORT.md).
// Same setup as playwright.e2e.config.ts, but the backend runs with --demo: the full catalogue
// (all 622 problems and the 110 Interview Prep questions) copied read-only from data/app.db, with
// none of your activity, local sandbox, offline fake AI. Ports 8120/5182 so it can run beside the
// dev servers and the normal e2e suite. Run with `npm run test:req`.
import { defineConfig } from '@playwright/test'
import { join } from 'node:path'
import { fileURLToPath } from 'node:url'

const BACKEND = fileURLToPath(new URL('../backend', import.meta.url))
const PYTHON = join(BACKEND, '.venv', 'Scripts', 'python.exe')

export default defineConfig({
  testDir: './requirements',
  testMatch: '*.req.ts',
  timeout: 90_000,
  expect: { timeout: 15_000 },
  workers: 1,
  reporter: [['list'], ['json', { outputFile: 'test-results/requirements.json' }]],
  use: {
    channel: 'msedge',
    baseURL: 'http://127.0.0.1:5182',
    viewport: { width: 1440, height: 960 },
    trace: 'retain-on-failure',
  },
  webServer: [
    {
      command: `"${PYTHON}" scripts/e2e_server.py --port 8120 --demo`,
      cwd: BACKEND,
      url: 'http://127.0.0.1:8120/api/meta',
      timeout: 240_000,
      reuseExistingServer: false,
    },
    {
      command: 'npx vite build --logLevel warn && npx vite preview --port 5182 --strictPort',
      timeout: 180_000,
      url: 'http://127.0.0.1:5182',
      env: { API_TARGET: 'http://127.0.0.1:8120' },
      reuseExistingServer: false,
    },
  ],
})
