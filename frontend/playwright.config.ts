// Visual tests: render each Bento page at 1440x960 with fixed fake API data and compare it
// against the approved mockup PNG in docs/design/bento/. Uses the Edge that ships with
// Windows, so no browser download is needed. Run with `npm run test:visual`.
import { defineConfig } from '@playwright/test'

export default defineConfig({
  testDir: './visual',
  testMatch: '*.visual.ts',
  timeout: 60_000,
  // One browser at a time: with several in parallel, headless Edge sometimes renders the
  // blurred glass layers differently under load, which makes pixel diffs flaky.
  workers: 1,
  use: {
    channel: 'msedge',
    baseURL: 'http://localhost:5173',
    viewport: { width: 1440, height: 960 },
  },
  webServer: { command: 'npm run dev', url: 'http://localhost:5173', reuseExistingServer: true },
})
