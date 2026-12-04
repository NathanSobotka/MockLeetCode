import { expect, test } from '@playwright/test'
import { offline, seedDraft } from './helpers'

const QUERY = `SELECT c.id, c.name
FROM Customers c
LEFT JOIN Orders o ON o.customer_id = c.id
WHERE o.id IS NULL
ORDER BY c.id;`

test('Databases track: a SQL problem opens in a SQL editor, runs, submits, and links its lesson', async ({ page }) => {
  const external = await offline(page)
  await page.goto('/problems')
  await page.getByRole('button', { name: 'DATABASES' }).click()
  await expect(page).toHaveURL(/mode=sql/)
  await page.getByText('Customers Who Never Ordered').click()
  await expect(page.getByRole('note')).toContainText('DATABASE · SQL')
  await expect(page.getByText('Tables', { exact: true })).toBeVisible()

  // The starter (SELECT * FROM Customers) loads but returns the wrong rows.
  await page.getByRole('button', { name: 'Run', exact: true }).click()
  await expect(page.getByText('LAST RUN 0/2')).toBeVisible()

  await seedDraft(page, 'never-ordered', QUERY, 'sql')
  await page.reload()
  await page.getByRole('button', { name: 'Run', exact: true }).click()
  await expect(page.getByText('LAST RUN 2/2')).toBeVisible()
  await page.getByRole('button', { name: 'Submit', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'ACCEPTED.' })).toBeVisible()

  await page.getByRole('button', { name: 'Back to code' }).click()
  await page.getByRole('link', { name: /LEARN: JOINS/ }).click()
  await expect(page.getByRole('heading', { name: 'JOINS', exact: true })).toBeVisible()
  await expect(page.locator('.prow')).toContainText('SOLVED')
  expect(external).toEqual([])
})

test('Roadmap has a Databases track and the main nav reaches the LLD questions', async ({ page }) => {
  await offline(page)
  await page.goto('/roadmap')
  await page.getByRole('button', { name: 'Databases' }).click()
  await expect(page).toHaveURL(/track=databases/)
  await expect(page.getByText('SELECT Basics').first()).toBeVisible()
  await page.getByRole('navigation', { name: 'Main' }).getByRole('link', { name: 'LLD' }).click()
  await expect(page).toHaveURL(/\/lld$/)
})
