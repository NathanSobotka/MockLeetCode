import { expect, test } from '@playwright/test'
import { offline, seedDraft } from './helpers'

// Typing in the workspace editor should indent like VS Code: one level deeper after a line ending
// in ':', the same level on ordinary lines, and one level back after return/pass/break/continue/raise.
// Type like a person (20 ms a key). With Playwright's default of no delay, Monaco 0.58
// sometimes applies Enter before its indent rules see the new line, so the test failed on
// lines a human would never type that fast. Checked: at a human speed every rule applies.
const TYPING = { delay: 20 }

test('the code editor auto-indents Python', async ({ page }) => {
  await offline(page)
  await seedDraft(page, 'next-taller-building', 'class Solution:')
  await page.goto('/problems/next-taller-building')
  const editor = page.locator('.monaco-editor').first()
  await editor.click()
  await page.keyboard.press('Control+End')
  await page.keyboard.press('Enter')
  await page.keyboard.type('def find_pair(self, amounts, target):', TYPING)
  await page.keyboard.press('Enter')
  await page.keyboard.type('for i in range(len(amounts)):', TYPING)
  await page.keyboard.press('Enter')
  await page.keyboard.type('if amounts[i] == target:', TYPING)
  await page.keyboard.press('Enter')
  await page.keyboard.type('return [i]', TYPING)
  await page.keyboard.press('Enter')
  await page.keyboard.type('x = 1', TYPING)
  // Monaco renders each line as a .view-line, with spaces as non-breaking spaces.
  const value = (await editor.locator('.view-line').allInnerTexts())
    .map((line) => line.replace(/ /g, ' ').trimEnd())
    .join('\n')
    .trimEnd()
  expect(value).toBe(
    'class Solution:\n' +
    '    def find_pair(self, amounts, target):\n' +
    '        for i in range(len(amounts)):\n' +
    '            if amounts[i] == target:\n' +
    '                return [i]\n' +
    '            x = 1',
  )
})

// Your code is kept when you leave the problem and come back, and also in a fresh browser
// profile (no localStorage: like another browser, cleared site data, or both servers restarted
// on another day), because the editor autosaves it to the database.
test('code in the editor survives leaving the page and a brand-new browser', async ({ page, browser }) => {
  await offline(page)
  await page.goto('/problems/next-taller-building')
  const editor = page.locator('.monaco-editor').first()
  await editor.click()
  await page.keyboard.press('Control+End')
  await page.keyboard.press('Enter')
  await page.keyboard.type('# autosave-check-42', TYPING)
  // Leave at once: the pending save must be written on the way out, not dropped.
  await page.getByRole('link', { name: 'Back to problems' }).click()
  await expect(page).toHaveURL(/\/problems$/)
  await page.goto('/problems/next-taller-building')
  await expect(page.locator('.monaco-editor .view-lines')).toContainText('autosave-check-42')

  const fresh = await browser.newContext() // a new profile: empty localStorage
  const other = await fresh.newPage()
  await offline(other)
  await other.goto('/problems/next-taller-building')
  await expect(other.locator('.monaco-editor .view-lines')).toContainText('autosave-check-42')
  await fresh.close()
})
