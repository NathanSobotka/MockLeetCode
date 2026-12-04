import { expect, test } from '@playwright/test'
import { fixture, preparePage, settle } from './compare'

// The LLD pages have no mockup: check they render offline and never scroll sideways.
for (const width of [1440, 1024]) {
  test(`LLD list renders without sideways scroll at ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 })
    const external = await preparePage(page, fixture('lld'))
    await page.goto('/lld')
    await expect(page.locator('.qrow')).toHaveCount(7)
    await settle(page)
    expect(external).toEqual([])
    expect(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)).toBeLessThanOrEqual(0)
  })

  test(`LLD workspace renders without sideways scroll at ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 })
    const external = await preparePage(page, fixture('lld-workspace'))
    await page.goto('/lld/parking-garage')
    await expect(page.getByRole('heading', { name: 'Parking Garage' })).toBeVisible()
    await expect(page.locator('li.current')).toContainText('Core classes')
    await settle(page)
    expect(external).toEqual([])
    expect(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)).toBeLessThanOrEqual(0)
  })
}
