import { expect, test } from '@playwright/test'
import { offline, seedDraft } from './helpers'

const FIXED = `class Solution:
    def shift_total(self, takings: List[int]) -> int:
        total = 0
        for i in range(len(takings)):
            total += takings[i]
        return total
`

test('Debug track: find the buggy program, fix one line, score 100 measured, rubric review completes it', async ({ page }) => {
  const external = await offline(page)
  await page.goto('/problems?mode=debug')
  await expect(page.getByRole('button', { name: 'DEBUG' })).toHaveAttribute('aria-pressed', 'true')
  await page.getByText('Debug: Shift Total').click()
  await expect(page.getByRole('note')).toContainText('This program has a bug')

  // The buggy program is prefilled: Run shows a failing visible test.
  await page.getByRole('button', { name: 'Run', exact: true }).click()
  await expect(page.getByText(/LAST RUN 1\/2/)).toBeVisible()

  // Fix it (seeded as the saved draft, then reload) and submit.
  await seedDraft(page, 'shift-total', FIXED)
  await page.reload()
  await page.getByRole('button', { name: 'Submit', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'ACCEPTED.' })).toBeVisible()
  await expect(page.getByText('FIX SCORE')).toBeVisible()
  await expect(page.getByText('1 line changed · the intended fix needs about 1')).toBeVisible()
  // The offline fake grades every rubric category 2/4: 0.5 * 100 + 0.5 * 50 = 75.
  await expect(page.getByText('MEASURED + AI REVIEW')).toBeVisible()
  await expect(page.locator('.qcard .big')).toHaveText('75/100')
  await expect(page.getByLabel('Rubric scores')).toContainText('Root cause')

  // Learn link from the banner opens the lesson with this problem listed.
  await page.getByRole('button', { name: 'Back to code' }).click()
  await page.getByRole('link', { name: /LEARN: OFF-BY-ONE/ }).click()
  await expect(page.getByRole('heading', { name: 'OFF-BY-ONE AND BOUNDARIES', exact: true })).toBeVisible()
  await expect(page.locator('.prow')).toContainText('SOLVED')
  expect(external).toEqual([])
})

test('Roadmap: debugging track lists its concepts with a Learn button', async ({ page }) => {
  await offline(page)
  await page.goto('/roadmap')
  await page.getByRole('button', { name: /DEBUGGING/ }).click()
  await expect(page).toHaveURL(/track=debugging/)
  await page.getByRole('button', { name: /OFF-BY-ONE/i }).first().click()
  await page.getByRole('link', { name: 'Learn Off-by-One and Boundaries' }).click()
  await expect(page.getByRole('heading', { name: 'OFF-BY-ONE AND BOUNDARIES', exact: true })).toBeVisible()
})
