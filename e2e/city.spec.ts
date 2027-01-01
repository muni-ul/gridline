import { expect, test } from '@playwright/test'

test('T03, T15, T16 · time, manual events, interlock and recovery', async ({ page }) => {
  const errors: string[] = []
  page.on('pageerror', (error) => errors.push(error.message))
  const button = (name: string) => page.getByRole('button', { name, exact: true })
  await page.goto('/')
  await button('Reset').click()
  const time = page.getByLabel('Simulation clock')
  await expect(time).toHaveText('00:00:00')
  await page.waitForTimeout(1120)
  await expect(time).toHaveText('00:00:00')
  await button('Step').press('Enter')
  await expect(time).toHaveText('00:00:01')
  await button('Traffic').click()
  await button('Ambulance').press('Space')
  await button('Step').click()
  await expect(time).toHaveText('00:00:02')
  await expect(page.getByText(/Cancel priority/)).toBeVisible()
  await button('Fault injection').click()
  await button('Conflicting greens').click()
  await button('Step').click()
  await expect(page.getByText(/raw NS\/EW G\/G/)).toBeVisible()
  await button('Recover').click()
  await button('Step').click()
  await expect(page.getByText('Recovery clearance', { exact: true })).toBeVisible()
  await button('4×').click()
  await button('Run').press('Enter')
  await expect(time).not.toHaveText('00:00:04')
  await button('Pause').click()
  await button('Reset').click()
  await expect(time).toHaveText('00:00:00')
  expect(errors).toEqual([])
})

for (const [width, height] of [
  [1440, 900],
  [1024, 768],
  [390, 844],
]) {
  test('Layout and controls at ' + width, async ({ page }, info) => {
    await page.setViewportSize({ width, height })
    await page.goto('/')
    await page.getByRole('button', { name: 'Pause' }).click()
    await page.evaluate(() => document.fonts.ready)
    await page.screenshot({ path: info.outputPath('city-' + width + '.png'), fullPage: true })
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(width)
    if (width === 1440)
      expect(await page.evaluate(() => document.documentElement.scrollHeight)).toBe(height)
    await page.getByLabel('Zoom in').click()
    await expect(page.getByLabel('City map')).toHaveAttribute('data-zoomed', 'true')
    await page.getByLabel('Fit city').click()
    await page.getByLabel('Scenario').selectOption('emergency')
    await expect(page.getByRole('button', { name: 'Pause' })).toBeVisible()
  })
}

test('T13 · all crossings drive the inspector and trace at the same tick', async ({ page }) => {
  await page.goto('/')
  await page.getByRole('button', { name: 'Pause' }).click()
  const time = await page.getByLabel('Simulation clock').textContent()
  for (const id of ['J-02', 'J-03', 'J-04', 'J-01']) {
    const site = page.getByRole('button', { name: 'Select junction ' + id })
    await site.click()
    await expect(site).toHaveAttribute('aria-pressed', 'true')
    await expect(page.getByLabel('Controller ' + id)).toBeVisible()
    await expect(page.getByLabel('Live trace ' + id)).toBeVisible()
    await expect(page.getByLabel('Simulation clock')).toHaveText(time!)
  }
  await page.getByRole('button', { name: 'Guided demo' }).click()
  await expect(page.getByText(/Follow J-01/)).toBeVisible()
  await page.getByRole('button', { name: 'Reset' }).click()
  await expect(page.getByText(/Follow J-01/)).toHaveCount(0)
})
