import { expect, test } from '@playwright/test'
import { offline } from './helpers'

test('LLD interview: answer, next stage, finish, graded on the rubric', async ({ page }) => {
  const external = await offline(page)
  await page.goto('/lld')
  await page.locator('.qrow', { hasText: /Parking/ }).click()
  await expect(page.locator('li.current')).toBeVisible()

  await page.locator('textarea.text').fill('Which vehicle sizes are there?')
  await page.getByRole('button', { name: 'Send', exact: true }).click()
  await expect(page.locator('.msg.interviewer').last()).toContainText('(Offline fake AI) You said:')

  await page.locator('button.advance').click()
  await expect(page.locator('li.current')).toContainText('Core classes')

  await page.getByRole('button', { name: 'Finish interview' }).click()
  await page.getByRole('button', { name: 'Unsure' }).click()
  await expect(page.getByText('Interview graded')).toBeVisible({ timeout: 30_000 })
  await expect(page.getByText(/Rubric\s*50%/)).toBeVisible() // fake grader scores every category 2/4
  await expect(page.locator('textarea.text')).toHaveCount(0) // finished: no composer
  expect(external).toEqual([])
})
