import { expect, test } from '@playwright/test'
import { fixture, preparePage, settle } from './compare'

// History has no mockup: these tests check it renders offline and never scrolls sideways.
for (const width of [1440, 1024]) {
  test(`History renders without sideways scroll at ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 })
    const external = await preparePage(page, fixture('history'))
    await page.goto('/history')
    await expect(page.getByRole('heading', { name: 'HISTORY.' })).toBeVisible()
    await expect(page.locator('tr.row')).toHaveCount(5)
    await settle(page)
    expect(external).toEqual([])
    expect(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)).toBeLessThanOrEqual(0)
  })
}
