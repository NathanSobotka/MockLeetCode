import { expect, test } from '@playwright/test'
import { diffRatio, fixture, preparePage, settle } from './compare'

// Known differences from the mockup: the list header also holds the FILTERS toggle
// (kept so search/status/source/starred filters stay reachable), and the nav has an extra LLD pill
// (the mockup predates it), which shifts the nav: ~0.3% of pixels, hence 0.015.
test('Problems matches AppProblems mockup at 1440x960', async ({ page }) => {
  const external = await preparePage(page, fixture('problems'))
  await page.goto('/problems')
  await settle(page)
  expect(external).toEqual([])
  expect(diffRatio(await page.screenshot(), 'Problems@1x.png')).toBeLessThan(0.015)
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

test('a long problem list and the concept list scroll inside their cards', async ({ page }) => {
  const routes = fixture('problems') as Record<string, any>
  const list = routes['/api/problems']
  const base = list.items
  list.items = Array.from({ length: 50 }, (_, i) => ({ ...base[i % base.length], slug: `p${i}`, number: i + 1 }))
  list.total = 50
  const progress = routes['/api/progress']
  const c0 = progress.concepts[0]
  progress.concepts = Array.from({ length: 40 }, (_, i) => ({ ...c0, slug: `c${i}`, name: `Concept ${i}` }))
  await preparePage(page, routes)
  await page.goto('/problems')
  await settle(page)
  for (const name of ['Problem list', 'Concepts']) {
    const region = page.getByRole('region', { name })
    const { scroll, client } = await region.evaluate((el) => ({ scroll: el.scrollHeight, client: el.clientHeight }))
    expect(scroll, `${name} should overflow`).toBeGreaterThan(client)
    await region.evaluate((el) => el.scrollTo(0, el.scrollHeight))
    expect(await region.evaluate((el) => el.scrollTop)).toBeGreaterThan(0)
  }
  // The page itself stays about one screen tall instead of growing with the list.
  expect(await page.evaluate(() => document.documentElement.scrollHeight)).toBeLessThan(1400)
})
