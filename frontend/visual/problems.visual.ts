import { expect, test } from '@playwright/test'
import { diffRatio, fixture, preparePage, settle } from './compare'

// Known differences from the mockup: the list header also holds the FILTERS toggle
// (kept so search/status/source/starred filters stay reachable).
test('Problems matches AppProblems mockup at 1440x960', async ({ page }) => {
  const external = await preparePage(page, fixture('problems'))
  await page.goto('/problems')
  await settle(page)
  expect(external).toEqual([])
  expect(diffRatio(await page.screenshot(), 'Problems@1x.png')).toBeLessThan(0.01)
})

for (const width of [1024]) {
  test(`Problems has no sideways scroll at ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 })
    await preparePage(page, fixture('problems'))
    await page.goto('/problems')
    await settle(page)
    expect(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)).toBeLessThanOrEqual(0)
  })
}
