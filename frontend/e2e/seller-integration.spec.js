import { randomUUID } from 'node:crypto'
import { expect, test } from '@playwright/test'
import AxeBuilder from '@axe-core/playwright'

const liveApi = process.env.DRYLEAF_LIVE_API
const api = process.env.VITE_API_URL || 'http://127.0.0.1:8000'
test.skip(!liveApi, 'Requires the disposable tests.live_api FastAPI server.')

test.beforeEach(async ({ page }) => {
  await page.route(api + '/**', (route) =>
    route.continue({
      url: route.request().url().replace(api, liveApi),
    }),
  )
})

async function createSeller(request) {
  const credentials = {
    email: `seller-${randomUUID()}@example.com`,
    password: 'TestPassword123!',
  }
  const registered = await request.post(`${liveApi}/auth/register`, {
    data: { ...credentials, name: 'Integration Seller', role: 'seller' },
  })
  expect(registered.status()).toBe(201)
  const login = await request.post(`${liveApi}/auth/login`, {
    data: credentials,
  })
  expect(login.ok()).toBe(true)
  const { access_token } = await login.json()
  return {
    ...credentials,
    headers: { Authorization: `Bearer ${access_token}` },
  }
}

async function addProduct(request, account, name, stock) {
  const response = await request.post(`${liveApi}/seller/products`, {
    headers: account.headers,
    data: {
      name,
      description: 'Integration test product',
      category: 'Fruit',
      price: '12.50',
      pack_size: '250 g',
      stock_quantity: stock,
      origin: 'Sri Lanka',
    },
  })
  expect(response.status()).toBe(201)
}

async function login(page, account) {
  await page.goto('/login')
  await page.getByLabel('Email address').fill(account.email)
  await page.getByLabel('Password', { exact: true }).fill(account.password)
  await page.getByRole('button', { name: 'Log in', exact: true }).click()
  await expect(page).toHaveURL(/\/seller\/dashboard$/)
  await expect(
    page.getByRole('heading', { name: 'Inventory', exact: true }),
  ).toBeVisible()
}

test('seller can add, edit and change availability through live APIs', async ({
  page,
  request,
}, testInfo) => {
  await page.setViewportSize({ width: 390, height: 844 })
  const account = await createSeller(request)
  await login(page, account)
  const sidebar = page.getByRole('navigation', { name: 'Seller workspace' })
  if (await page.getByRole('button', { name: 'Menu', exact: true }).isVisible())
    await page.getByRole('button', { name: 'Menu', exact: true }).click()
  await sidebar.getByRole('link', { name: 'My Products' }).click()
  await expect(page.getByText(/No products yet/)).toBeVisible()
  if (await page.getByRole('button', { name: 'Menu', exact: true }).isVisible())
    await page.getByRole('button', { name: 'Menu', exact: true }).click()
  await sidebar.getByRole('link', { name: 'Add Product' }).click()
  await page.getByLabel('Product name').fill('Dried jackfruit')
  await page.getByLabel('Category').fill('Fruit')
  await page.getByLabel('Pack size').fill('250 g')
  await page.getByLabel('Origin').fill('Sri Lanka')
  await page.getByLabel('Price', { exact: true }).fill('12.50')
  await page.getByLabel('Stock quantity').fill('0')
  await page.getByLabel('Description').fill('Synthetic integration product')
  await page.getByLabel(/Ingredients/).fill('Jackfruit')
  await page.getByRole('button', { name: 'Create product' }).click()
  await expect(page.getByText('Product added.')).toBeVisible()
  const card = page
    .getByRole('listitem')
    .filter({ has: page.getByRole('heading', { name: 'Dried jackfruit' }) })
  await expect(card.getByText(/Out of stock/)).toBeVisible()
  await card.getByRole('link', { name: 'Edit Dried jackfruit' }).click()
  await page.reload()
  await expect(page.getByLabel('Stock quantity')).toHaveAttribute(
    'readonly',
    '',
  )
  await page.setViewportSize({ width: 1440, height: 1000 })
  expect(
    await page.locator('html').evaluate((root) => root.scrollWidth),
  ).toBeLessThanOrEqual(1440)
  if (process.env.DRYLEAF_CAPTURE_SELLER) {
    await page.screenshot({
      path: testInfo.outputPath('edit-product-desktop.png'),
      fullPage: true,
    })
  }
  await page.setViewportSize({ width: 390, height: 844 })
  await page.getByLabel('Price', { exact: true }).fill('13.75')
  await page.getByLabel(/Ingredients/).fill('')
  await page.getByRole('button', { name: 'Save changes' }).click()
  await expect(page.getByText('Product updated.')).toBeVisible()
  const priceLabel =
    process.env.VITE_MARKETPLACE_CURRENCY === 'USD'
      ? 'Price 13.75 USD'
      : 'Price 13.75 · currency not configured'
  await expect(card.getByText(priceLabel, { exact: true })).toBeVisible()
  page.once('dialog', (dialog) => dialog.accept())
  await card.getByRole('button', { name: 'Deactivate Dried jackfruit' }).click()
  await expect(card.getByText('Inactive', { exact: true })).toBeVisible()
  await page.reload()
  await expect(card.getByText('Inactive', { exact: true })).toBeVisible()
  await card.getByRole('button', { name: 'Activate Dried jackfruit' }).click()
  await expect(card.getByText('Active', { exact: true })).toBeVisible()
  expect(
    await page.locator('html').evaluate((root) => root.scrollWidth),
  ).toBeLessThanOrEqual(390)
  await page.getByRole('button', { name: 'Menu', exact: true }).click()
  expect(
    await sidebar.evaluate((nav) => nav.scrollWidth <= nav.clientWidth),
  ).toBe(true)
  if (process.env.DRYLEAF_CAPTURE_SELLER) {
    await page.screenshot({
      path: testInfo.outputPath('my-products-mobile.png'),
      fullPage: true,
    })
  }
  const inventory = await request.get(`${liveApi}/seller/products`, {
    headers: account.headers,
  })
  expect((await inventory.json()).items[0]).toMatchObject({
    price: '13.75',
    ingredients: null,
    stock_quantity: 0,
    is_active: true,
  })
  if (await page.getByRole('button', { name: 'Menu', exact: true }).isVisible())
    await page.getByRole('button', { name: 'Menu', exact: true }).click()
  await sidebar.getByRole('link', { name: 'Overview' }).click()
  await expect(
    page.getByRole('heading', { name: 'Inventory', exact: true }),
  ).toBeVisible()
})

test('real seller API: empty account, owned inventory, refresh and error recovery', async ({
  page,
  request,
}) => {
  const own = await createSeller(request)
  const other = await createSeller(request)
  await addProduct(request, other, 'Another seller private stock', 999)
  await login(page, own)
  await expect(page.getByText('No products yet')).toBeVisible()
  await expect(
    page.getByRole('link', { name: 'Add your first product' }),
  ).toBeVisible()
  await addProduct(request, own, 'Own mango', 5)
  await addProduct(request, own, 'Own sold out', 0)
  await page.reload()
  await expect(page.getByRole('heading', { name: 'Own mango' })).toBeVisible()
  await expect(page.locator('#inventory .seller-row')).toHaveCount(2)
  await expect(
    page
      .locator('dt')
      .filter({ hasText: 'Total products' })
      .locator('..')
      .locator('dd'),
  ).toHaveText('2')
  await expect(page.getByText('250 g · 5 packs')).toBeVisible()
  await expect(page.getByText('250 g · 0 packs')).toBeVisible()
  await expect(page.getByText('Another seller private stock')).toHaveCount(0)
  await expect(page.getByText(/No fulfillments yet/)).toBeVisible()
  await expect(page.getByText('0 pending fulfillments')).toBeVisible()
  await expect(
    page.getByText(/Own revenue|Forecast error|Low stock/),
  ).toHaveCount(0)
  let failing = true
  await page.route(api + '/seller/dashboard', (route) =>
    failing
      ? route.fulfill({
          status: 503,
          json: { detail: 'Dashboard temporarily unavailable' },
        })
      : route.fallback(),
  )
  await page.reload()
  await expect(page.getByRole('alert')).toContainText(
    'Dashboard temporarily unavailable',
  )
  await expect(page.getByText('No products yet')).toHaveCount(0)
  failing = false
  await page.getByRole('button', { name: 'Try again' }).click()
  await expect(page.getByRole('heading', { name: 'Own mango' })).toBeVisible()
  await page.getByRole('button', { name: 'Log out' }).click()
  await expect(page).toHaveURL(/\/login$/)
  await page.goto('/seller/dashboard')
  await expect(page).toHaveURL(/\/login$/)
})

for (const width of [1440, 768, 390]) {
  test(`live seller inventory fits and is accessible at ${width}px`, async ({
    page,
    request,
  }, testInfo) => {
    const account = await createSeller(request)
    await addProduct(request, account, 'Own mango', 5)
    await page.setViewportSize({ width, height: 960 })
    await login(page, account)
    await expect(page.getByRole('heading', { name: 'Own mango' })).toBeVisible()
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= window.innerWidth,
      ),
    ).toBe(true)
    const audit = await new AxeBuilder({ page })
      .withTags(['wcag2a', 'wcag2aa', 'wcag21aa'])
      .analyze()
    expect(audit.violations).toEqual([])
    await page.screenshot({
      path: testInfo.outputPath(`seller-live-${width}.png`),
      fullPage: true,
    })
  })
}
