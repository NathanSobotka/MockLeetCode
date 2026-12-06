// Black-box requirement tests through the browser: docs/SPECIFICATION.md.
// Each title starts with the requirement IDs it checks; docs/BLACKBOX-REPORT.md is built from
// the JSON results (test-results/requirements.json). The app is driven only through its UI, on
// a throwaway server with the full catalogue (playwright.req.config.ts).
import { expect, test, type Page } from '@playwright/test'
import { offline } from '../e2e/helpers'

const nav = (page: Page) => page.getByRole('navigation', { name: 'Main' })

test('REQ-NAV-01 REQ-DATA-02 the main navigation reaches every page, with no requests leaving the machine', async ({ page }) => {
  const external = await offline(page)
  await page.goto('/')
  for (const [label, url] of [['Problems', /\/problems$/], ['Interview Prep', /\/interview-prep$/], ['LLD', /\/lld$/],
    ['Roadmap', /\/roadmap$/], ['Progress', /\/progress$/], ['Home', /\/$/]] as const) {
    await nav(page).getByRole('link', { name: label, exact: true }).click()
    await expect(page).toHaveURL(url)
  }
  await nav(page).getByRole('link', { name: 'Progress', exact: true }).click()
  await page.getByRole('link', { name: /HISTORY/ }).click()
  await expect(page).toHaveURL(/\/history$/)
  await nav(page).getByRole('link', { name: 'Progress', exact: true }).click()
  await page.getByRole('link', { name: /AI SETTINGS/ }).click()
  await expect(page).toHaveURL(/\/settings$/)
  expect(external).toEqual([])
})

test('REQ-PROB-02 the problem list filters by track and difficulty', async ({ page }) => {
  await offline(page)
  await page.goto('/problems')
  await page.getByRole('button', { name: 'DATABASES' }).click()
  await expect(page).toHaveURL(/mode=sql/)
  await expect(page.getByText('Customers Who Never Ordered')).toBeVisible()
  await page.getByRole('button', { name: 'DEBUG', exact: true }).click()
  await expect(page).toHaveURL(/mode=debug/)
  await expect(page.getByText('Customers Who Never Ordered')).toHaveCount(0)
  await page.getByRole('group', { name: 'Filter by difficulty' }).getByRole('button', { name: 'HARD' }).click()
  await expect(page).toHaveURL(/difficulty=hard/)
})

test('REQ-PROB-09 an unknown page or problem shows a way back instead of crashing', async ({ page }) => {
  await offline(page)
  await page.goto('/no/such/page')
  await expect(page.getByRole('heading', { name: /PAGE NOT/ })).toBeVisible()
  await page.goto('/problems/no-such-problem')
  await expect(page.getByText('COULD NOT LOAD THIS PROBLEM')).toBeVisible()
  await page.getByRole('link', { name: 'Back to problems' }).click()
  await expect(page).toHaveURL(/\/problems$/)
})

test('REQ-PREP-01..08 Interview Prep: 110 ranked questions, classic names, filters survive reload, disclaimer, opens the workspace', async ({ page }) => {
  await offline(page)
  await page.goto('/')
  await nav(page).getByRole('link', { name: 'Interview Prep' }).click()
  const rows = page.getByRole('region', { name: 'Interview questions' }).getByRole('link')
  await expect(rows).toHaveCount(110)
  await expect(rows.first()).toContainText('#1')
  await expect(page.getByText('ASKED AS: NUMBER OF ISLANDS')).toBeVisible()
  await expect(rows.first().locator('.tag.most')).toHaveCount(1)                       // one "asked most" tag
  await expect(page.getByText(/STUDY GUIDE, NOT OFFICIAL DATA/)).toBeVisible()
  await expect(page.getByRole('group', { name: 'Filter by company' }).getByRole('button', { name: /Amazon/ })).toContainText('/')

  await page.getByRole('group', { name: 'Filter by company' }).getByRole('button', { name: /Airbnb/ }).click()
  await page.getByRole('group', { name: 'Filter by difficulty' }).getByRole('button', { name: 'HARD' }).click()
  await expect(page).toHaveURL(/company=airbnb/)
  await expect(page).toHaveURL(/difficulty=hard/)
  const filtered = await rows.count()
  expect(filtered).toBeGreaterThan(0)
  expect(filtered).toBeLessThan(110)
  for (const r of await rows.all()) {
    await expect(r).toContainText('AIRBNB')
    await expect(r).toContainText('HARD')
  }
  await page.reload()                                                                  // filters live in the URL
  await expect(rows).toHaveCount(filtered)
  await rows.first().click()
  await expect(page).toHaveURL(/\/problems\/[a-z0-9-]+$/)
  await expect(page.locator('.monaco-editor').first()).toBeVisible()
})

test('REQ-SAVE-06 Reset (two clicks) restores the starter code', async ({ page }) => {
  await offline(page)
  await page.route('**/api/problems/*/code', (route) => route.fulfill({ json: { code_saved_at: null } }))
  await page.goto('/problems/valid-anagram')
  const lines = page.locator('.monaco-editor .view-lines')
  await expect(lines).toContainText('class Solution')
  await page.locator('.monaco-editor').first().click()
  await page.keyboard.press('Control+End')
  await page.keyboard.type('\n# scratch-work-123', { delay: 20 })
  await expect(lines).toContainText('scratch-work-123')
  await page.getByRole('button', { name: 'RESET' }).click()
  await page.getByRole('button', { name: 'CLICK AGAIN TO RESET' }).click()
  await expect(lines).not.toContainText('scratch-work-123')
  await expect(lines).toContainText('class Solution')
})

test('REQ-EDIT-07 REQ-NF-04 the code editor downloads only on editor pages', async ({ page }) => {
  await offline(page)
  const editorChunks: string[] = []
  page.on('request', (r) => { if (/monaco|editor\.worker/i.test(r.url())) editorChunks.push(r.url()) })
  for (const path of ['/', '/problems', '/interview-prep', '/roadmap', '/progress', '/lld']) {
    await page.goto(path)
    await page.waitForLoadState('networkidle')
  }
  expect(editorChunks).toEqual([])
  await page.goto('/problems/valid-anagram')
  await expect(page.locator('.monaco-editor').first()).toBeVisible()
  expect(editorChunks.length).toBeGreaterThan(0)
})

test('REQ-ROAD-01 REQ-ROAD-02 the roadmap shows concepts in tiers and opens a lesson', async ({ page }) => {
  await offline(page)
  await page.goto('/roadmap')
  await expect(page.locator('h2').first()).toBeVisible()           // tier headings
  await page.getByRole('button', { name: 'Databases' }).click()   // lessons belong to the practice tracks
  await page.getByRole('button', { name: /^Joins/ }).click()
  await expect(page.getByRole('heading', { name: 'JOINS', exact: true })).toBeVisible()
  await page.getByRole('link', { name: 'Learn Joins' }).click()
  await expect(page).toHaveURL(/\/learn\/[a-z0-9-]+$/)
  await expect(page.locator('h1').first()).toBeVisible()
})

test('REQ-PROG-01 REQ-DASH-01 progress and dashboard show their sections', async ({ page }) => {
  await offline(page)
  await page.goto('/progress')
  await expect(page.getByRole('img', { name: /Activity, last 12 weeks/ })).toBeVisible()
  await expect(page.getByRole('heading', { name: 'WEEKLY' })).toBeVisible()
  await expect(page.getByRole('heading', { name: 'BY CONCEPT' })).toBeVisible()
  await page.goto('/')
  await expect(page.getByText(/STREAK/i).first()).toBeVisible()
})

test('REQ-PROB-13 starring a problem shows the star in the lists', async ({ page }) => {
  await offline(page)
  await page.goto('/problems/contains-duplicate')
  const star = page.getByRole('button', { name: /☆ STAR|★ STARRED/ })
  await expect(star).toHaveAttribute('aria-pressed', 'false')
  await star.click()
  await expect(star).toHaveAttribute('aria-pressed', 'true')
  await page.goto('/interview-prep')
  await expect(page.getByRole('link', { name: /Contains Duplicate/ }).getByLabel('starred')).toBeVisible()
})

// Error guessing. These two simulate a failure at the network layer (page.route), because the
// shared requirements server can't be stopped or have its AI removed mid-run. Each simulated
// answer is exactly what the real failure sends: Vite's 502 text/plain when the backend is
// stopped (checked by hand against a stopped backend), and the 503 body that a server with no AI
// key returns (proved for real in backend/tests/blackbox: test_REQ_AI_05_..., server --no-ai).

test('REQ-NF-07 with the backend stopped, pages and buttons say so plainly', async ({ page }) => {
  await offline(page)
  await page.goto('/problems/valid-anagram')
  await expect(page.locator('.monaco-editor').first()).toBeVisible()
  await page.route('**/api/**', (route) => route.fulfill({ status: 502, contentType: 'text/plain', body: '' }))
  await page.getByRole('button', { name: 'Run', exact: true }).click()
  await expect(page.getByText(/Could not reach the server\. Is the backend running\?/)).toBeVisible()
  await page.goto('/problems')
  await expect(page.getByText(/Could not load problems: Could not reach the server/)).toBeVisible({ timeout: 15_000 })
  await expect(page.getByText('Bad Gateway')).toHaveCount(0)
})

test('REQ-AI-05 with no AI key, the tutor explains how to set one up and links to AI settings', async ({ page }) => {
  await offline(page)
  const noKey = { detail: { message: 'No Gemini API key. Set GEMINI_API_KEY in the repo-root .env and restart the backend.', code: 'llm' } }
  await page.route('**/api/sessions/*/chat', (route) => route.fulfill({ status: 503, json: noKey }))
  await page.goto('/problems/climbing-stairs')
  const box = page.getByRole('textbox', { name: /Message the tutor/ })
  await expect(box).toBeEnabled()
  await box.fill('Where do I start?')
  await page.getByRole('button', { name: 'Send' }).click()
  await expect(page.getByText(noKey.detail.message)).toBeVisible()
  await page.getByRole('link', { name: 'AI settings →' }).click()
  await expect(page).toHaveURL(/\/settings$/)
})
