import { expect, test } from '@playwright/test'
import { diffRatio, fixture, preparePage, settle } from './compare'

// The mockup's sample text disagrees slightly with its own sample data ("One review"
// beside three review rows, "5.2H" for bars summing to 5.8h, "WED" for a Thursday), so
// those few words always differ: about 0.2% of the screen. 1% leaves room for font
// anti-aliasing but still fails on any real layout or colour change.
test('Dashboard matches AppDashboard mockup at 1440x960', async ({ page }) => {
  const external = await preparePage(page, { '/api/dashboard': fixture('dashboard') })
  await page.goto('/')
  await settle(page)
  expect(external, 'the page must not load anything from the internet').toEqual([])
  const ratio = diffRatio(await page.screenshot(), 'Dashboard@1x.png')
  expect(ratio).toBeLessThan(0.01)
})

for (const width of [1024]) {
  test(`Dashboard has no sideways scroll at ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 })
    await preparePage(page, { '/api/dashboard': fixture('dashboard') })
    await page.goto('/')
    await settle(page)
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)
    expect(overflow).toBeLessThanOrEqual(0)
  })
}
