import { expect, test } from '@playwright/test'
import { diffRatio, fixture, preparePage, settle } from './compare'

// Known difference from AppRoadmap: the selected card also lists score, attempts,
// clean-day streak and prerequisites (they were on the old page and help decide what next).
test('Roadmap matches AppRoadmap mockup at 1440x960', async ({ page }) => {
  const external = await preparePage(page, fixture('roadmap'))
  await page.goto('/roadmap?c=stacks')
  await expect(page.getByRole('heading', { name: 'STACKS' })).toBeVisible()
  await settle(page)
  expect(external).toEqual([])
  expect(diffRatio(await page.screenshot(), 'Roadmap@1x.png')).toBeLessThan(0.02)
})

for (const width of [1024]) {
  test(`Roadmap has no sideways scroll at ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 })
    await preparePage(page, fixture('roadmap'))
    await page.goto('/roadmap')
    await settle(page)
    expect(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)).toBeLessThanOrEqual(0)
  })
}
