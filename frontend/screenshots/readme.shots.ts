// Takes the README screenshots. Before the pictures, three problems are solved the normal way
// (open a session, Submit a correct solution, Finish) in the throwaway demo database, so the
// Dashboard and Progress pages have something to show.
import { expect, test, type Page } from '@playwright/test'
import { fileURLToPath } from 'node:url'

const OUT = fileURLToPath(new URL('../../docs/screenshots/', import.meta.url))

const SOLUTIONS: Record<string, string> = {
  'two-sum': `class Solution:
    def two_sum(self, nums: List[int], target: int) -> List[int]:
        seen = {}  # value -> index
        for i, x in enumerate(nums):
            if target - x in seen:
                return [seen[target - x], i]
            seen[x] = i
        return []
`,
  'valid-anagram': `class Solution:
    def is_anagram(self, s: str, t: str) -> bool:
        return sorted(s) == sorted(t)
`,
  'balanced-brackets': `class Solution:
    def is_balanced(self, snippet: str) -> bool:
        pairs = {")": "(", "]": "[", "}": "{"}
        stack = []
        for ch in snippet:
            if ch in pairs:
                if not stack or stack.pop() != pairs[ch]:
                    return False
            else:
                stack.append(ch)
        return not stack
`,
}

async function solve(page: Page, slug: string) {
  const session = await (await page.request.post(`/api/problems/${slug}/session`, { data: { timed: false } })).json()
  const result = await (await page.request.post(`/api/problems/${slug}/submit`, { data: { code: SOLUTIONS[slug], language: 'python' } })).json()
  expect(result.verdict, `${slug}: ${JSON.stringify(result.failing_case)}`).toBe('passed')
  const done = await page.request.post(`/api/sessions/${session.id}/finish`, { data: { outcome: 'solved', confidence: 2 } })
  expect(done.ok()).toBe(true)
}

async function shot(page: Page, name: string) {
  await page.waitForLoadState('networkidle')
  await page.waitForTimeout(500) // let charts and fonts settle
  await page.screenshot({ path: `${OUT}${name}.png` })
}

test('README screenshots', async ({ page }) => {
  for (const slug of Object.keys(SOLUTIONS)) await solve(page, slug)

  await page.goto('/')
  await shot(page, 'dashboard')

  await page.goto('/problems')
  await shot(page, 'problems')

  await page.goto('/interview-prep')
  await expect(page.getByRole('heading', { name: 'INTERVIEW PREP.' })).toBeVisible()
  await shot(page, 'interview-prep')

  await page.goto('/problems/two-sum')
  await expect(page.locator('.monaco-editor .view-lines')).toContainText('seen')
  await shot(page, 'workspace')

  await page.goto('/roadmap')
  await shot(page, 'roadmap')

  await page.goto('/progress')
  await shot(page, 'progress')

  await page.goto('/lld')
  await shot(page, 'lld')
})
