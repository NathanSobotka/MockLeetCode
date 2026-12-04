import { expect, test } from '@playwright/test'
import { offline } from './helpers'

// Runs last (file order): the Dashboard reflects the earlier tests' solve and give-up.
test('Dashboard reflects the solved problem and the session count', async ({ page }) => {
  const external = await offline(page)
  await page.goto('/')
  await expect(page.locator('.big').first()).toHaveText('3/5') // pair-to-target + shift-total (debug) + never-ordered (SQL) solved
  await expect(page.getByText(/3 EASY · 0 MED · 0 HARD/)).toBeVisible()
  // Up next never offers a problem you've already solved.
  await expect(page.getByText('Pair to Target in a Sorted Ledger')).toHaveCount(0)
  // Two problem sessions were finished before this one opens the page.
  await expect(page.getByText(/SESSION \d+/)).toBeVisible()
  expect(external).toEqual([])
})
