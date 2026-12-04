import type { Page } from '@playwright/test'

/** Block and record anything that tries to leave this machine: the app must work offline. */
export async function offline(page: Page): Promise<string[]> {
  const external: string[] = []
  await page.route((url) => url.hostname !== '127.0.0.1' && url.hostname !== 'localhost', (route) => {
    external.push(route.request().url())
    route.abort()
  })
  return external
}

/** Put code in the editor by seeding the workspace's own saved draft (no Monaco typing). */
export async function seedDraft(page: Page, slug: string, code: string, language = 'python') {
  await page.addInitScript(([key, value]) => localStorage.setItem(key, value), [`mocklc:draft:${slug}:${language}`, code])
}

export const PAIR_OK = `class Solution:
    def find_pair(self, amounts, target):
        left, right = 0, len(amounts) - 1
        while left < right:
            total = amounts[left] + amounts[right]
            if total == target:
                return [left, right]
            if total < target:
                left += 1
            else:
                right -= 1
        return [-1, -1]
`

export const BRACKETS_WRONG = `class Solution:
    def is_balanced(self, snippet):
        return snippet.count("(") == snippet.count(")")
`
