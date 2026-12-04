// End-to-end tests (Phase 7): the real backend and frontend, driven in Edge.
// - Backend: backend/scripts/e2e_server.py on :8100 builds a throwaway SQLite DB in a temp
//   folder, loads a few problems + the LLD questions, and runs with SANDBOX_MODE=local and
//   LLM_PROVIDER=fake (no key, no network). Your data/app.db is never opened.
// - Frontend: the production build via vite preview on :5180, proxying /api to :8100, so the
//   normal dev servers can keep running.
// Tests share one database and run in order (workers: 1); each test uses its own problem
// or checks state relative to what it did. Run with `npm run test:e2e`.
import { defineConfig } from '@playwright/test'
import { join } from 'node:path'
import { fileURLToPath } from 'node:url'

const BACKEND = fileURLToPath(new URL('../backend', import.meta.url))
const PYTHON = join(BACKEND, '.venv', 'Scripts', 'python.exe')

export default defineConfig({
  testDir: './e2e',
  testMatch: '*.e2e.ts',
  timeout: 90_000,
  expect: { timeout: 15_000 },
  workers: 1,
  fullyParallel: false,
  use: {
    channel: 'msedge',
    baseURL: 'http://127.0.0.1:5180',
    viewport: { width: 1440, height: 960 },
    trace: 'retain-on-failure',
  },
  webServer: [
    {
      command: `"${PYTHON}" scripts/e2e_server.py --port 8100`,
      cwd: BACKEND,
      url: 'http://127.0.0.1:8100/api/meta',
      timeout: 180_000,
      reuseExistingServer: false,
    },
    {
      // The production build, served by vite preview (it reuses server.proxy). A second
      // `vite` dev process for the same project is refused while the normal one runs.
      command: 'npx vite build --logLevel warn && npx vite preview --port 5180 --strictPort',
      timeout: 180_000,
      url: 'http://127.0.0.1:5180',
      env: { API_TARGET: 'http://127.0.0.1:8100' },
      reuseExistingServer: false,
    },
  ],
})
