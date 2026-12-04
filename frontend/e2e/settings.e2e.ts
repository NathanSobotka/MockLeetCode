import { expect, test } from '@playwright/test'
import { offline } from './helpers'

test('Settings: providers listed without keys; a keyless provider cannot be saved', async ({ page }) => {
  const external = await offline(page)
  await page.goto('/settings')
  await expect(page.getByTestId('in-use')).toHaveText('OFFLINE FAKE AI (TEST MODE)')
  // The e2e backend blanks every key, so each provider reports NO KEY.
  await expect(page.getByRole('radio')).toHaveCount(4)
  await expect(page.getByRole('radio', { name: /Google Gemini/ })).toContainText('NO KEY')

  await page.getByRole('radio', { name: /Google Gemini/ }).click()
  await expect(page.locator('.setup pre')).toContainText('GEMINI_API_KEY=your-key-here')
  await expect(page.locator('#model')).toHaveValue('gemini-3.8-flash')
  // No key in .env: saving is blocked, so the app can't be switched to a provider that can't answer.
  await expect(page.getByRole('button', { name: 'Save', exact: true })).toBeDisabled()
  await expect(page.getByRole('button', { name: 'Test connection' })).toBeDisabled()
  await page.getByRole('button', { name: 'Use .env defaults' }).click()
  await expect(page.getByRole('status')).toContainText('Back to the .env defaults: OFFLINE FAKE AI (TEST MODE)')
  const status = await (await page.request.get('/api/llm/status')).json()
  expect(JSON.stringify(status)).not.toMatch(/sk-|AIza/)
  expect(external).toEqual([])
})
