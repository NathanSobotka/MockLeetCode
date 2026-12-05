// README screenshots (docs/screenshots/*.png): `npm run screenshots`.
// Same setup as the end-to-end tests, but the backend runs with --demo: a throwaway copy of
// data/app.db's content (all problems) with none of your activity, so the pictures show the
// full app and nothing personal. Other ports than the e2e run, so both can coexist.
import { defineConfig } from '@playwright/test'
import { join } from 'node:path'
import { fileURLToPath } from 'node:url'

const BACKEND = fileURLToPath(new URL('../backend', import.meta.url))
const PYTHON = join(BACKEND, '.venv', 'Scripts', 'python.exe')

export default defineConfig({
  testDir: './screenshots',
  testMatch: '*.shots.ts',
  timeout: 180_000,
  workers: 1,
  use: {
    channel: 'msedge',
    baseURL: 'http://127.0.0.1:5181',
    viewport: { width: 1440, height: 960 },
  },
  webServer: [
    {
      command: `"${PYTHON}" scripts/e2e_server.py --port 8110 --demo`,
      cwd: BACKEND,
      url: 'http://127.0.0.1:8110/api/meta',
      timeout: 180_000,
      reuseExistingServer: false,
    },
    {
      command: 'npx vite build --logLevel warn && npx vite preview --port 5181 --strictPort',
      timeout: 180_000,
      url: 'http://127.0.0.1:5181',
      env: { API_TARGET: 'http://127.0.0.1:8110' },
      reuseExistingServer: false,
    },
  ],
})
