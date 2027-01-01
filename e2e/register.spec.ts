import { expect, test } from '@playwright/test'

test('the production bundle decodes the reset register', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByText('All red · Q 101 · D 000')).toBeVisible()
})
