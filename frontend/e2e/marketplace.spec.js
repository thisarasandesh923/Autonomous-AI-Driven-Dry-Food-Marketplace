import { randomUUID } from 'node:crypto'
import { expect, test } from '@playwright/test'
import AxeBuilder from '@axe-core/playwright'

const live = process.env.DRYLEAF_LIVE_API
test.skip(
  !live || process.env.VITE_DATA_MODE !== 'api',
  'Requires an isolated FastAPI database and API mode.',
)
test.use({ trace: 'off' })

async function register(request, role) {
  const account = {
    name: `Catalogue ${role}`,
    email: `${randomUUID()}@example.com`,
    password: `Test-${randomUUID()}!`,
    role,
  }
  expect(
    (await request.post(`${live}/auth/register`, { data: account })).status(),
  ).toBe(201)
  return account
}

async function login(page, account) {
  await page.goto('/login')
  await page.getByLabel('Email address').fill(account.email)
  await page.getByLabel('Password', { exact: true }).fill(account.password)
  await page.getByRole('button', { name: 'Log in', exact: true }).click()
  await expect(page).toHaveURL(new RegExp(`/${account.role}/dashboard$`))
}

test('buyer discovers seller-created packs, filters, paginates and opens details', async ({
  page,
  request,
}, info) => {
  const renderErrors = []
  page.on('pageerror', (error) => renderErrors.push(error.message))
  page.on('console', (message) => {
    if (message.type() === 'error' && message.text().includes('same key'))
      renderErrors.push(message.text())
  })
  const seller = await register(request, 'seller')
  const session = await request.post(`${live}/auth/login`, {
    data: { email: seller.email, password: seller.password },
  })
  expect(session.ok()).toBe(true)
  const headers = {
    Authorization: `Bearer ${(await session.json()).access_token}`,
  }
  const category = `Fruit ${randomUUID().slice(0, 8)}`
  const body = {
    name: 'Dried mango',
    description: 'Golden fruit slices',
    category,
    origin: 'Matale',
    price: '12.50',
    pack_size: '250 g',
    stock_quantity: 2,
  }
  const created = await request.post(`${live}/seller/products`, {
    headers,
    data: body,
  })
  expect(created.status()).toBe(201)
  const mango = await created.json()
  expect(
    (
      await request.post(`${live}/seller/products`, {
        headers,
        data: {
          ...body,
          name: 'Dried lime',
          description: 'Tart lime powder',
          price: '8.00',
          stock_quantity: 0,
        },
      })
    ).status(),
  ).toBe(201)

  await login(page, await register(request, 'buyer'))
  await page.getByRole('link', { name: /Continue shopping/i }).click()
  await page.getByLabel('Category name').fill(category)
  await page.getByRole('button', { name: 'Apply filters' }).click()
  await expect(page.locator('.product-card')).toHaveCount(2)
  await page.getByRole('link', { name: mango.name, exact: true }).click()
  await page.getByRole('link', { name: /Browse seller’s products/ }).click()
  await expect(page).toHaveURL(new RegExp('seller_id=' + mango.seller_id))
  await page.getByLabel('Category name').fill(category)
  await page.getByLabel('Minimum', { exact: true }).fill('8.00')
  await page.getByLabel('Maximum', { exact: true }).fill('8.00')
  await page
    .getByRole('combobox', { name: 'Stock', exact: true })
    .selectOption('false')
  await page.getByRole('button', { name: 'Apply filters' }).click()
  await expect(page.locator('.product-card')).toHaveCount(1)
  await page.getByRole('link', { name: 'Dried lime', exact: true }).click()
  await expect(page.getByLabel('Quantity', { exact: true })).toHaveText('0')
  await expect(
    page.getByRole('button', { name: 'Increase quantity' }),
  ).toBeDisabled()
  await page.getByRole('button', { name: 'Back to shop pantry' }).click()
  await expect(
    page.getByRole('combobox', { name: 'Stock', exact: true }),
  ).toHaveValue('false')
  await page.goto(`/products?category=${category}&page_size=1`)
  await page.getByLabel('Sort:').selectOption('price_asc')
  await expect(page.locator('.product-card h3')).toHaveText('Dried lime')
  await page.getByRole('button', { name: 'Next' }).click()
  await expect(page.locator('.product-card h3')).toHaveText(mango.name)
  await page.getByLabel('Search product names and descriptions').fill('SLICES')
  await page.getByRole('button', { name: 'Search', exact: true }).click()
  await expect(page.getByText('Page 1 of 1')).toBeVisible()
  await expect(page.locator('.product-card')).toContainText('12.50')
  await expect(page.locator('.product-card')).toContainText(
    'In stock · 2 packs',
  )
  await expect(page.locator('.product-card')).toContainText('250 g')
  async function inspectScreen(name) {
    for (const width of [390, 768, 1440]) {
      await page.setViewportSize({ width, height: 960 })
      expect(
        await page.locator('html').evaluate((root) => root.scrollWidth),
      ).toBeLessThanOrEqual(width)
      await page.screenshot({
        path: info.outputPath(`${name}-${width}.png`),
        fullPage: true,
      })
    }
    const audit = await new AxeBuilder({ page })
      .withTags(['wcag2a', 'wcag2aa', 'wcag21aa'])
      .analyze()
    expect(audit.violations.map((item) => item.id)).toEqual([])
  }
  await inspectScreen('catalogue')
  await page.getByRole('link', { name: mango.name, exact: true }).click()
  await expect(page).toHaveURL(new RegExp(`/products/${mango.id}$`))
  await expect(
    page.getByRole('heading', { name: mango.name, exact: true }),
  ).toBeVisible()
  await expect(page.locator('.detail-price')).toHaveText(
    process.env.VITE_MARKETPLACE_CURRENCY === 'USD'
      ? '12.50 USD / 250 g'
      : '12.50 / 250 g',
  )
  await expect(page.locator('.product-seller-label')).toContainText(seller.name)
  await page.getByRole('button', { name: 'Increase quantity' }).click()
  await expect(page.getByLabel('Quantity', { exact: true })).toHaveText('2')
  await expect(
    page.getByRole('button', { name: 'Increase quantity' }),
  ).toBeDisabled()
  const added = page.waitForResponse(
    (response) =>
      response.url() === `${live}/buyer/cart/items` &&
      response.request().method() === 'POST',
  )
  await page.getByRole('button', { name: 'Add to cart' }).click()
  const addition = await added
  expect(addition.status()).toBe(201)
  expect(addition.request().postDataJSON()).toEqual({
    product_id: mango.id,
    quantity: 2,
  })
  await expect(page.getByText('Added to your cart.')).toBeVisible()
  await inspectScreen('details')
  await page.getByRole('link', { name: 'View cart' }).click()
  await page.reload()
  const total =
    process.env.VITE_MARKETPLACE_CURRENCY === 'USD' ? '25.00 USD' : '25.00'
  await expect(page.getByText(`Total (2 packs) · ${total}`)).toBeVisible()
  await page.goBack()
  await expect(page).toHaveURL(new RegExp(`/products/${mango.id}$`))
  expect(
    (
      await request.patch(`${live}/seller/products/${mango.id}/availability`, {
        headers,
        data: { is_active: false },
      })
    ).ok(),
  ).toBe(true)
  await page.reload()
  await expect(page.getByRole('alert')).toContainText('Product not found')
  await page.getByRole('button', { name: 'Back to shop pantry' }).click()
  await expect(page.getByText(/No foods match your selection/)).toBeVisible()
  expect(renderErrors).toEqual([])
})

test('guest and seller cannot open the live catalogue', async ({
  page,
  request,
}) => {
  await page.goto('/products')
  await expect(page).toHaveURL(/\/login$/)
  await login(page, await register(request, 'seller'))
  await page.goto('/products/1')
  await expect(page).toHaveURL(/\/seller\/dashboard$/)
  await expect(page.locator('.detail-summary')).toHaveCount(0)
})

test('catalogue network failure can be retried without showing demo data', async ({
  page,
  request,
}) => {
  // Login renders the dashboard before the session check finishes. Going
  // offline earlier would test a failed session restore instead of the catalogue.
  const account = await register(request, 'buyer')
  const [session] = await Promise.all([
    page.waitForResponse(
      (response) =>
        response.url() === live + '/auth/me' &&
        response.request().method() === 'GET',
    ),
    login(page, account),
  ])
  expect(session.status()).toBe(200)
  expect(await session.finished()).toBeNull()
  await page.context().setOffline(true)
  await page.getByRole('link', { name: /Continue shopping/i }).click()
  await expect(page.getByRole('alert')).toContainText('Unable to reach DryLeaf')
  await expect(page.locator('.product-card')).toHaveCount(0)
  await page.context().setOffline(false)
  await page.getByRole('button', { name: 'Try again' }).click()
  await expect(
    page.getByRole('region', { name: 'Product results' }),
  ).toBeVisible()
})
