import { expect, test } from '@playwright/test'
import { offline } from './helpers'

// The e2e server loads five problems; three of them are on the Interview Prep list.
test('Interview Prep lists common questions with their companies, filters by company, and opens one', async ({ page }) => {
  const external = await offline(page)
  await page.goto('/')
  await page.getByRole('navigation', { name: 'Main' }).getByRole('link', { name: 'Interview Prep' }).click()
  await expect(page.getByRole('heading', { name: 'INTERVIEW PREP.' })).toBeVisible()

  const rows = page.getByRole('region', { name: 'Interview questions' }).getByRole('link')
  await expect(rows).toHaveCount(3)
  // Most commonly reported first: Valid Parentheses (rank 7) leads.
  const first = rows.first()
  await expect(first).toContainText('ASKED AS: VALID PARENTHESES')
  await expect(first.locator('.tag.most')).toHaveText('AMAZON')
  await expect(first.locator('.tag')).toContainText(['AMAZON', 'META', 'GOOGLE'])

  // Company filter: only questions reported at LinkedIn (Valid Parentheses is; the others aren't).
  await page.getByRole('group', { name: 'Filter by company' }).getByRole('button', { name: /LinkedIn/ }).click()
  await expect(page).toHaveURL(/company=linkedin/)
  await expect(rows).toHaveCount(1)
  await expect(page.getByText('ASKED AT LINKEDIN')).toBeVisible()

  // Opening a question goes to the normal workspace.
  await rows.first().click()
  await expect(page).toHaveURL(/\/problems\/balanced-brackets$/)
  await expect(page.locator('.monaco-editor').first()).toBeVisible()
  expect(external).toEqual([])
})
