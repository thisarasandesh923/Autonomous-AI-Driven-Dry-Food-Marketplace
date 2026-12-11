import { test, expect } from '@playwright/test'
import AxeBuilder from '@axe-core/playwright'
import { randomUUID } from 'node:crypto'

test.use({ trace: 'off' })
for (const width of [390, 768, 1440]) {
  test(`public storefront at ${width}px`, async ({ page }, info) => {
    const errors = []
    page.on('pageerror', (e) => errors.push(e.message))
    page.on('console', (m) => {
      if (m.type() === 'error') errors.push(m.text())
    })
    await page.setViewportSize({ width, height: width === 390 ? 844 : 960 })
    await page.goto('/')
    await expect(page.getByRole('heading', { level: 1 })).toHaveText(
      'Discover the island pantry.',
    )
    await page.evaluate(() => document.fonts.ready)
    for (const img of await page.locator('img').all())
      expect(
        await img.evaluate((el) => el.complete && el.naturalWidth > 0),
      ).toBe(true)
    expect(
      await page.locator('html').evaluate((el) => el.scrollWidth),
    ).toBeLessThanOrEqual(width)
    await page.screenshot({
      path: info.outputPath('landing-' + width + '.png'),
      fullPage: true,
    })
    expect(
      (
        await new AxeBuilder({ page })
          .withTags(['wcag2a', 'wcag2aa', 'wcag21aa', 'wcag22aa'])
          .analyze()
      ).violations.map((v) => v.id),
    ).toEqual([])
    const menu = page.getByRole('button', { name: /^(?:Close menu|Menu)$/ })
    if (width < 961) {
      await menu.focus()
      await page.keyboard.press('Enter')
      await expect(menu).toHaveAttribute('aria-expanded', 'true')
      if (width === 390)
        await page.screenshot({
          path: info.outputPath('mobile-navigation.png'),
        })
      await page.keyboard.press('Escape')
      await expect(menu).toBeFocused()
      await menu.click()
    }
    await page
      .getByRole('navigation', { name: 'Main navigation' })
      .getByText('How it works')
      .click()
    await expect(page).toHaveURL(/\/#how-it-works$/)
    await expect(
      page.getByRole('heading', { name: 'How DryLeaf works' }),
    ).toBeInViewport()
    if (width < 961) {
      await expect(menu).toHaveAttribute('aria-expanded', 'false')
      await expect(menu).toBeFocused()
    }
    for (const [label, role] of [
      ['Join as buyer', 'buyer'],
      ['Become a seller', 'seller'],
    ]) {
      await page
        .locator('#how-it-works')
        .getByRole('link', { name: label })
        .click()
      await expect(page.getByLabel('Account role')).toHaveValue(role)
      if (width === 1440)
        await page.screenshot({
          path: info.outputPath(role + '-registration.png'),
          fullPage: true,
        })
      expect(
        await page.locator('html').evaluate((el) => el.scrollWidth),
      ).toBeLessThanOrEqual(width)
      await page.goBack()
    }
    await page.locator('header').getByRole('link', { name: 'Sign in' }).click()
    await expect(
      page.getByRole('heading', { name: 'Welcome back' }),
    ).toBeVisible()
    if (width === 1440)
      await page.screenshot({
        path: info.outputPath('login.png'),
        fullPage: true,
      })
    expect(errors).toEqual([])
  })
}

test('buyer category survives registration, login and reload with the real API', async ({
  page,
}) => {
  test.skip(
    !process.env.DRYLEAF_LIVE_API || process.env.VITE_DATA_MODE !== 'api',
    'Requires the isolated API.',
  )
  const email = randomUUID() + '@example.com',
    password = 'Test-' + randomUUID() + '!'
  await page.goto('/')
  await page.getByRole('link', { name: /Dried fruits.*Mango/ }).click()
  await expect(page).toHaveURL(/\/login$/)
  await page.reload()
  await page
    .getByRole('link', { name: 'Create an account', exact: true })
    .click()
  await expect(page.getByLabel('Account role')).toHaveValue('buyer')
  await page.getByLabel('Full name').fill('Storefront buyer')
  await page.getByLabel('Email address').fill(email)
  await page.getByLabel('Password', { exact: true }).fill(password)
  await page.getByRole('button', { name: 'Create account' }).click()
  await expect(page.getByText('Account created. Please log in.')).toBeVisible()
  await page.getByLabel('Email address').fill(email)
  await page.getByLabel('Password', { exact: true }).fill(password)
  const seen = page.waitForResponse(
    (r) =>
      r.url().startsWith(process.env.DRYLEAF_LIVE_API + '/products?') &&
      r.status() === 200,
  )
  await page.getByRole('button', { name: 'Log in' }).click()
  await seen
  await expect(page).toHaveURL(/\/products\?category=Dried%20fruits$/)
  await expect(page.getByLabel('Category name')).toHaveValue('Dried fruits')
})
