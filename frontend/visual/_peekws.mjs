import { chromium } from '@playwright/test'
import { readFileSync } from 'node:fs'
const [out, width = '1440'] = process.argv.slice(2)
const data = JSON.parse(readFileSync('C:/MockLeetCode/frontend/visual/fixtures/workspace.json', 'utf8'))
const b = await chromium.launch({ channel: 'msedge' })
const p = await b.newPage({ viewport: { width: +width, height: 960 } })
await p.clock.setFixedTime(new Date('2026-12-03T21:00:00'))
p.on('pageerror', (e) => console.error('pageerror:', e.message))
p.on('console', (m) => m.type() === 'error' && console.error('console:', m.text()))
await p.route((u) => u.pathname.startsWith('/api/'), (r) => r.fulfill({ json: data[new URL(r.request().url()).pathname] ?? {} }))
await p.goto('http://localhost:5173/problems/next-taller-building')
await p.evaluate(() => document.fonts.ready); await p.waitForTimeout(1500)
await p.getByRole('button', { name: 'Run', exact: true }).click(); await p.waitForTimeout(600)
if (process.argv[4] === 'submit') { await p.getByRole('button', { name: 'Submit', exact: true }).click(); await p.waitForTimeout(800); await p.mouse.move(0, 0) }
await p.screenshot({ path: out, fullPage: width !== '1440' })
console.log('scrollW-clientW', await p.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth))
await b.close()
