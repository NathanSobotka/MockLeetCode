// Shared helpers for the visual tests: answer /api/* from a fixture, freeze the clock,
// and measure how many pixels differ from a mockup PNG.
import type { Page } from '@playwright/test'
import { readFileSync } from 'node:fs'
import { createRequire } from 'node:module'

const { PNG } = createRequire(import.meta.url)('playwright-core/lib/utilsBundle')
const MOCKUPS = new URL('../../docs/design/bento/', import.meta.url)

export function fixture(name: string): Record<string, unknown> {
  return JSON.parse(readFileSync(new URL(`./fixtures/${name}.json`, import.meta.url), 'utf8'))
}

/** routes maps an API path (e.g. "/api/dashboard") to the JSON it should return.
 * Returns the list of requests that tried to leave localhost (they are blocked): the app
 * must work offline, so every test asserts this list stays empty. */
export async function preparePage(page: Page, routes: Record<string, unknown>): Promise<string[]> {
  const external: string[] = []
  await page.route((url) => url.hostname !== 'localhost' && url.hostname !== '127.0.0.1', (route) => {
    external.push(route.request().url())
    route.abort()
  })
  await page.clock.setFixedTime(new Date('2026-12-03T21:00:00'))
  await page.route((url) => url.pathname.startsWith('/api/'), (route) => {
    const path = new URL(route.request().url()).pathname
    route.fulfill({ json: routes[path] ?? {} })
  })
  return external
}

export async function settle(page: Page) {
  await page.evaluate(() => document.fonts.ready)
  await page.waitForTimeout(300)
}

/** Share of pixels (0..1) whose largest channel difference exceeds `tol`. `rows` limits the
 * comparison to the top N pixel rows, for pages that add content below what the mockup drew. */
export function diffRatio(shot: Buffer, mockupFile: string, tol = 24, rows?: number): number {
  const A = PNG.sync.read(shot)
  const B = PNG.sync.read(readFileSync(new URL(mockupFile, MOCKUPS)))
  if (A.width !== B.width || A.height !== B.height) return 1
  let bad = 0
  const end = Math.min(A.height, rows ?? A.height) * A.width * 4
  for (let i = 0; i < end; i += 4) {
    const d = Math.max(Math.abs(A.data[i] - B.data[i]), Math.abs(A.data[i + 1] - B.data[i + 1]), Math.abs(A.data[i + 2] - B.data[i + 2]))
    if (d > tol) bad++
  }
  return bad / (end / 4)
}
