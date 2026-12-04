// Dev helper: screenshot a route with a fixture. node visual/_peek.mjs <route> <fixture> <width> <out>
import { chromium } from '@playwright/test'
import { readFileSync } from 'node:fs'
const [route, fx, w, out] = process.argv.slice(2)
const data = JSON.parse(readFileSync(new URL(`./fixtures/${fx}.json`, import.meta.url), 'utf8'))
const b = await chromium.launch({ channel: 'msedge' })
const p = await b.newPage({ viewport: { width: +w, height: 960 } })
await p.clock.setFixedTime(new Date('2026-12-03T21:00:00'))
p.on('pageerror', (e) => console.error('pageerror:', e.message))
await p.route((u) => u.pathname.startsWith('/api/'), (r) => {
  const path = new URL(r.request().url()).pathname
  r.fulfill({ json: data[path] ?? (fx === 'dashboard' ? data : {}) })
})
await p.goto('http://localhost:5173' + route); await p.evaluate(() => document.fonts.ready); await p.waitForTimeout(400)
await p.screenshot({ path: out })
await b.close()
