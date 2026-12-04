import { expect, test } from '@playwright/test'
import { diffRatio, fixture, preparePage, settle } from './compare'

// Known differences from AppProgress: the recent card says RECENT ATTEMPTS and links to
// History; days after today are blank in the heatmap; a third row (weekly charts, totals,
// interview lists) sits below the fold; mastered concepts carry a star.
test('Progress matches AppProgress mockup at 1440x960', async ({ page }) => {
  const external = await preparePage(page, fixture('progress'))
  await page.goto('/progress')
  await expect(page.getByText('ACCEPTANCE · 41 SUBMISSIONS')).toBeVisible()
  await settle(page)
  expect(external).toEqual([])
  // Rows 1-2 only (y < 670): row 3 is extra content where the mockup has empty space.
  expect(diffRatio(await page.screenshot(), 'Progress@1x.png', 24, 670)).toBeLessThan(0.02)
})

for (const width of [1024]) {
  test(`Progress has no sideways scroll at ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 })
    await preparePage(page, fixture('progress'))
    await page.goto('/progress')
    await settle(page)
    expect(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)).toBeLessThanOrEqual(0)
  })
}
