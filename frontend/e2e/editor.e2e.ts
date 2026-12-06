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

// ---- More of the VS Code behaviour (docs/SPECIFICATION.md REQ-EDIT-01..06) -----------------

/** The editor's text, as rendered (Monaco shows spaces as non-breaking spaces). */
async function editorText(page: import('@playwright/test').Page) {
  return (await page.locator('.monaco-editor').first().locator('.view-line').allInnerTexts())
    .map((line) => line.replace(/\u00a0/g, ' ').trimEnd())
    .join('\n')
    .trimEnd()
}

/** Type each line, pressing Enter between them; a line may be a key name like 'Shift+Tab'. */
async function typeLines(page: import('@playwright/test').Page, lines: string[]) {
  for (const [i, line] of lines.entries()) {
    if (i) await page.keyboard.press('Enter')
    if (line.startsWith('KEY:')) await page.keyboard.press(line.slice(4))
    else await page.keyboard.type(line, TYPING)
  }
}

async function openWith(page: import('@playwright/test').Page, slug: string, seed: string, language = 'python') {
  await offline(page)
  // Don't autosave into the shared e2e database: other tests open these problems too.
  await page.route('**/api/problems/*/code', (route) => route.fulfill({ json: { code_saved_at: null } }))
  await seedDraft(page, slug, seed, language)
  await page.goto(`/problems/${slug}`)
  await page.locator('.monaco-editor').first().click()
  await page.keyboard.press('Control+End')
  await page.keyboard.press('Enter')
}

test('REQ-EDIT-02/04/05 continue/break/raise outdent, else snaps back, Shift+Tab dedents', async ({ page }) => {
  await openWith(page, 'next-taller-building', 'class Solution:')
  await typeLines(page, [
    'def f(self, xs):',
    'for x in xs:',
    'if x < 0:',
    'continue',          // -> back to the `if` level
    'elif x == 0:',
    'y = 1',
    'else:',             // typed inside the elif body: snaps back under `elif`
    'raise ValueError(x)',
    'KEY:Shift+Tab',     // raise outdented to the `for` body; one more level to the def body
  ])
  await page.keyboard.type('return xs', TYPING)
  expect(await editorText(page)).toBe(
    'class Solution:\n' +
    '    def f(self, xs):\n' +
    '        for x in xs:\n' +
    '            if x < 0:\n' +
    '                continue\n' +
    '            elif x == 0:\n' +
    '                y = 1\n' +
    '            else:\n' +
    '                raise ValueError(x)\n' +
    '        return xs',
  )
})

// Monaco moves except/finally one level left of the block above (VS Code's built-in rules do
// the same; neither searches for the matching `try`). Known edge case, also in VS Code: right
// after a nested block you closed with Shift+Tab, it may pick the nested level; press Shift+Tab.
test('REQ-EDIT-01/04 try / except / finally line up; with indents', async ({ page }) => {
  await openWith(page, 'next-taller-building', 'class Solution:')
  await typeLines(page, [
    'def g(self, path):',
    'try:',
    'data = read(path)',
    'except OSError:',   // typed in the try body: snaps under try
    'data = None',
    'finally:',          // snaps under try
    'with lock:',
    'print(data)',
  ])
  expect(await editorText(page)).toBe(
    'class Solution:\n' +
    '    def g(self, path):\n' +
    '        try:\n' +
    '            data = read(path)\n' +
    '        except OSError:\n' +
    '            data = None\n' +
    '        finally:\n' +
    '            with lock:\n' +
    '                print(data)',
  )
})

test('REQ-EDIT-03 Enter inside brackets opens an indented line; ordinary lines keep their level', async ({ page }) => {
  await openWith(page, 'next-taller-building', 'class Solution:\n    def h(self):')
  await typeLines(page, ['total = 0', 'nums = ['])
  await page.keyboard.press('Enter')
  await page.keyboard.type('1, 2,', TYPING)
  expect(await editorText(page)).toBe(
    'class Solution:\n' +
    '    def h(self):\n' +
    '        total = 0\n' +
    '        nums = [\n' +
    '            1, 2,\n' +
    '        ]',
  )
})

test('REQ-EDIT-06 the SQL editor does not use the Python rules', async ({ page }) => {
  await openWith(page, 'never-ordered', 'SELECT 1', 'sql')
  await typeLines(page, ['-- note:', 'SELECT name', 'FROM Customers'])
  expect(await editorText(page)).toBe('SELECT 1\n-- note:\nSELECT name\nFROM Customers')
})

test('REQ-EDIT-05 Tab indents by 4 spaces; Tab and Shift+Tab move a selected block', async ({ page }) => {
  await openWith(page, 'next-taller-building', 'class Solution:\n    def t(self):')
  await page.keyboard.type('a = 1', TYPING)               // auto-indented into the def body
  await page.keyboard.press('Enter')
  await page.keyboard.type('b = 2', TYPING)
  await page.keyboard.press('Home')                        // Home goes to the first non-space character
  await page.keyboard.press('Tab')                         // one level deeper: 4 spaces, not a tab
  expect(await editorText(page)).toBe('class Solution:\n    def t(self):\n        a = 1\n            b = 2')

  await page.keyboard.press('Shift+Tab')
  await page.keyboard.press('Shift+ArrowUp')               // select both body lines
  await page.keyboard.press('Tab')                         // the whole block moves right...
  expect(await editorText(page)).toBe('class Solution:\n    def t(self):\n            a = 1\n            b = 2')
  await page.keyboard.press('Shift+Tab')                   // ...and back
  expect(await editorText(page)).toBe('class Solution:\n    def t(self):\n        a = 1\n        b = 2')
})

test('REQ-EDIT-08 pasted code keeps its own nesting, placed at the cursor\'s level', async ({ page, context }) => {
  await context.grantPermissions(['clipboard-read', 'clipboard-write'])
  await openWith(page, 'next-taller-building', 'class Solution:\n    def s(self, xs):')
  // Copied from somewhere with no indentation at all: the block must land in the def body with
  // its inner line still one level deeper than the `for`.
  await page.evaluate(() => navigator.clipboard.writeText('total = 0\nfor x in xs:\n    total += x\nreturn total'))
  await page.keyboard.press('Control+V')
  expect(await editorText(page)).toBe(
    'class Solution:\n' +
    '    def s(self, xs):\n' +
    '        total = 0\n' +
    '        for x in xs:\n' +
    '            total += x\n' +
    '        return total',
  )
})
