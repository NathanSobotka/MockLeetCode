import { expect, test, type Page } from '@playwright/test'
import { diffRatio, fixture, preparePage, settle } from './compare'

// Known differences from AppWorkspace: the description card also has a STAR toggle, the
// test counts line and PAST ATTEMPTS; the editor tab bar has RESET and GIVE UP; the tests
// card has CUSTOM INPUT; hints count to 5 levels (the mockup says 1/3); Monaco colours a few
// builtins (len, enumerate) as keywords. The timer ticks, so it may differ by a second.
// AppResult: the dots put failures last (the API reports a count, not which hidden test
// failed); the HINT text is the fixed per-verdict advice, not an AI explanation.
const URL = '/problems/next-taller-building'

async function openAndRun(page: Page) {
  const external = await preparePage(page, fixture('workspace'))
  await page.goto(URL)
  await page.getByRole('button', { name: 'Run', exact: true }).click()
  await expect(page.getByText('LAST RUN 2/3')).toBeVisible()
  await page.mouse.move(0, 0)
  await settle(page)
  return external
}

test('Workspace matches AppWorkspace mockup at 1440x960', async ({ page }) => {
  const external = await openAndRun(page)
  expect(external).toEqual([])
  expect(diffRatio(await page.screenshot(), 'Workspace@1x.png')).toBeLessThan(0.03)
})

test('Submit shows the result screen matching AppResult', async ({ page }) => {
  const external = await openAndRun(page)
  await page.getByRole('button', { name: 'Submit', exact: true }).click()
  await expect(page.getByText('SUBMISSION #4')).toBeVisible()
  await page.mouse.move(0, 0)
  await settle(page)
  expect(external).toEqual([])
  expect(diffRatio(await page.screenshot(), 'Submission result@1x.png')).toBeLessThan(0.03)
  await page.getByRole('button', { name: 'Fix code' }).click()
  await expect(page.getByText('LAST SUBMIT 12/14')).toBeVisible()
})

for (const width of [1024]) {
  test(`Workspace and result have no sideways scroll at ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 })
    await openAndRun(page)
    const overflow = () => page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)
    expect(await overflow()).toBeLessThanOrEqual(0)
    await page.getByRole('button', { name: 'Submit', exact: true }).click()
    await expect(page.getByText('SUBMISSION #4')).toBeVisible()
    expect(await overflow()).toBeLessThanOrEqual(0)
  })
}
