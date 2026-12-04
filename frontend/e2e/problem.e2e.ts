import { expect, test } from '@playwright/test'
import { BRACKETS_WRONG, PAIR_OK, offline, seedDraft } from './helpers'

// Real backend (throwaway DB, local sandbox, offline fake AI). Tests run in this order and
// share the database, so later checks (Progress, History) see what earlier ones did.

test('solve a problem: Run, Submit, review, confidence, then Progress and History show it', async ({ page }) => {
  const external = await offline(page)
  await seedDraft(page, 'pair-to-target', PAIR_OK)
  await page.goto('/problems/pair-to-target')
  await expect(page.getByRole('heading', { name: /PAIR TO TARGET/ })).toBeVisible()

  await page.getByRole('button', { name: 'Run', exact: true }).click()
  await expect(page.getByText(/LAST RUN (\d+)\/\1$/)).toBeVisible()

  await page.getByRole('button', { name: 'Submit', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'ACCEPTED.' })).toBeVisible()
  await expect(page.getByText('EVERY TEST PASSED')).toBeVisible()
  // AI code review from the offline fake (a schema-shaped canned answer).
  await expect(page.getByRole('heading', { name: 'CODE REVIEW', exact: true })).toBeVisible()
  await expect(page.getByText('Fake summary (offline test mode).')).toBeVisible()

  // Closing the session: the confidence prompt sets the review interval.
  await page.getByRole('button', { name: 'Confident', exact: true }).click()
  await expect(page.getByText(/SESSION RECORDED/)).toBeVisible()
  await expect(page.getByText(/✓ CLEAN SOLVE/)).toBeVisible()

  await page.goto('/progress')
  await expect(page.locator('.solved .big')).toHaveText('2/5') // + the debug problem solved in debug.e2e.ts (5 problems incl. one SQL)
  await expect(page.locator('.srow').first()).toContainText('Pair to Target')
  await expect(page.locator('.srow').first()).toContainText('AC')

  await page.goto('/history')
  const row = page.locator('tr.row', { hasText: 'Pair to Target' })
  await expect(row).toContainText('Solved')
  await row.click()
  await expect(page.locator('.detail-row')).toContainText('14 days') // clean solve -> 14-day review
  expect(external).toEqual([])
})

test('fail, ask Claude why, use Need Help, give up, then the walkthrough opens', async ({ page }) => {
  const external = await offline(page)
  await seedDraft(page, 'balanced-brackets', BRACKETS_WRONG)
  await page.goto('/problems/balanced-brackets')
  await expect(page.getByRole('heading', { name: /BALANCED BRACKETS/ })).toBeVisible()

  await page.getByRole('button', { name: 'Submit', exact: true }).click()
  await expect(page.getByRole('heading', { name: /WRONG/ })).toBeVisible()
  await expect(page.getByText(/FAILING CASE · (HIDDEN|VISIBLE) TEST \d+/)).toBeVisible()

  // "Ask Claude why" goes back to the code and sends the failing input to the tutor chat.
  await page.getByRole('button', { name: 'Ask Claude why' }).click()
  await expect(page.locator('.msg.user').first()).toContainText('Why does my code fail on')
  await expect(page.locator('.msg.assistant').first()).toContainText('(Offline fake AI) You said: "Why does my code fail on')
  await expect(page.getByText('HINTS 0/5')).toBeVisible() // chatting never counts as help

  // Need Help is hidden until asked for, and opening it does not raise the level.
  await page.getByRole('button', { name: 'Next hint' }).click()
  await expect(page.getByText('HINTS 0/5')).toBeVisible()
  await page.getByRole('button', { name: /Get level 1 help/ }).click()
  await expect(page.getByText('Coach · level 1')).toBeVisible()
  await expect(page.getByText('HINTS 1/5')).toBeVisible()

  // Give Up needs a second click.
  await page.getByRole('button', { name: 'GIVE UP', exact: true }).click()
  await page.getByRole('button', { name: 'CLICK AGAIN TO GIVE UP' }).click()
  await expect(page.getByText(/GAVE UP · RECORDED/)).toBeVisible()
  await expect(page.getByText(/STRUGGLE 100\/100/)).toBeVisible()
  await page.getByRole('button', { name: 'Learn it step by step' }).click()
  await expect(page.getByRole('heading', { name: 'Learn it step by step' })).toBeVisible()

  await page.goto('/history')
  const row = page.locator('tr.row', { hasText: 'Balanced Brackets' })
  await expect(row).toContainText('Gave up')
  await row.click()
  await expect(page.locator('.detail-row')).toContainText('1 day') // gave up -> back tomorrow
  expect(external).toEqual([])
})

test('Roadmap: pick a concept and practice it', async ({ page }) => {
  const external = await offline(page)
  await page.goto('/roadmap?c=stacks')
  await expect(page.getByRole('heading', { name: 'STACKS' })).toBeVisible()
  await page.getByRole('link', { name: 'Practice Stacks' }).click()
  await expect(page).toHaveURL(/\/problems\?concept=stacks/)
  await expect(page.getByText('Balanced Brackets').first()).toBeVisible()
  await expect(page.getByText('Next Taller Building').first()).toBeVisible()
  await expect(page.getByText('Pair to Target')).toHaveCount(0)
  expect(external).toEqual([])
})
