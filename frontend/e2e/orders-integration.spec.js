import { randomUUID } from 'node:crypto'
import { execFileSync } from 'node:child_process'
import { expect, test } from '@playwright/test'

const live = process.env.DRYLEAF_LIVE_API
const python = process.env.DRYLEAF_PG_PYTHON
if (live && (!python || process.env.VITE_DATA_MODE !== 'api' || process.env.VITE_API_URL !== live)) {
  throw new Error('Live order tests require the PostgreSQL runner and explicit API mode.')
}
test.skip(!live, 'Requires the isolated DryLeaf PostgreSQL integration API')
test.use({ trace: 'off' })

async function createAccount(request, role) {
  const account = {
    name: `Order Test ${role}`,
    email: `${role}-${randomUUID()}@example.com`,
    password: `Test-${randomUUID()}!`,
    role,
  }
  const response = await request.post(`${live}/auth/register`, {
    data: account,
  })
  expect(response.status()).toBe(201)
  return account
}

async function signIn(page, account) {
  await page.goto('/login')
  await page.getByLabel('Email address').fill(account.email)
  await page.getByLabel('Password', { exact: true }).fill(account.password)
  await page.getByRole('button', { name: 'Log in', exact: true }).click()
  await expect(page).toHaveURL(new RegExp(`/${account.role}/dashboard$`))
}

test('buyer recovers a checkout after a lost response and tracks seller fulfillment', async ({
  browser,
  request,
  baseURL,
}) => {
  const buyer = await createAccount(request, 'buyer')
  const seller = await createAccount(request, 'seller')
  const sellerLogin = await request.post(`${live}/auth/login`, {
    data: { email: seller.email, password: seller.password },
  })
  expect(sellerLogin.status()).toBe(200)
  const sellerToken = (await sellerLogin.json()).access_token
  const listing = await request.post(`${live}/seller/products`, {
    headers: { Authorization: `Bearer ${sellerToken}` },
    data: {
      name: 'Dried Pineapple',
      description: 'DryLeaf test product',
      category: 'Fruit',
      pack_size: '250 g',
      price: '12.50',
      stock_quantity: 6,
      origin: 'Sri Lanka',
    },
  })
  expect(listing.status()).toBe(201)
  const productId = (await listing.json()).id

  const buyerPage = await browser.newPage({
    baseURL,
    viewport: { width: 390, height: 844 },
  })
  const sellerPage = await browser.newPage({ baseURL })
  try {
    await signIn(buyerPage, buyer)
    const catalogueResponse = buyerPage.waitForResponse((response) => {
      const url = new URL(response.url())
      return url.origin === live && url.pathname === '/products' && response.ok()
    })
    await buyerPage.goto('/products?search=Dried+Pineapple')
    const catalogue = await (await catalogueResponse).json()
    expect(catalogue.items).toEqual(expect.arrayContaining([expect.objectContaining({ id: productId })]))
    await expect(buyerPage.locator(`a[href="/products/${productId}"]`).first()).toBeVisible()
    await buyerPage.getByRole('link', { name: 'My Orders' }).click()
    await expect(buyerPage.getByText('No orders to show.')).toBeVisible()
    await buyerPage.goto(`/products/${productId}`)
    await buyerPage
      .getByRole('button', { name: 'Add to cart', exact: true })
      .click()
    await expect(buyerPage.getByText('Added to your cart.')).toBeVisible()
    await buyerPage.getByRole('link', { name: 'View cart' }).click()
    await buyerPage.getByRole('spinbutton', { name: 'Quantity' }).fill('2')
    await buyerPage.getByRole('button', { name: 'Update', exact: true }).click()
    await expect(buyerPage.getByText(/Total \(2 packs\)/)).toBeVisible()
    await buyerPage.getByRole('button', { name: 'Remove', exact: true }).click()
    await expect(buyerPage.getByText(/Your cart is empty/)).toBeVisible()
    await buyerPage.goto(`/products/${productId}`)
    await buyerPage.getByRole('button', { name: 'Increase quantity' }).click()
    await buyerPage
      .getByRole('button', { name: 'Add to cart', exact: true })
      .click()
    await expect(buyerPage.getByText('Added to your cart.')).toBeVisible()
    await buyerPage.getByRole('link', { name: 'View cart' }).click()
    await buyerPage.getByRole('link', { name: 'Proceed to checkout' }).click()
    await expect(buyerPage.getByText(/Test payment is simulated/)).toBeVisible()

    async function fillDelivery() {
      for (const [label, value] of [
        ['Recipient name', 'Order Test Recipient'],
        ['Phone', '0771234567'],
        ['Address line 1', 'Test address'],
        ['City', 'Matara'],
        ['Postal code', '81000'],
        ['Country', 'Sri Lanka'],
      ]) {
        await buyerPage.getByLabel(label, { exact: true }).fill(value)
      }
    }

    // Let PostgreSQL commit the first request, then lose only the browser response.
    let orderId
    let originalKey
    await buyerPage.route(`${live}/buyer/orders`, async (route) => {
      if (route.request().method() !== 'POST') return route.continue()
      originalKey = route.request().headers()['idempotency-key']
      const response = await route.fetch()
      expect(response.status()).toBe(201)
      orderId = (await response.json()).id
      await route.abort()
    })
    await fillDelivery()
    await buyerPage.getByRole('button', { name: 'Confirm order' }).click()
    await expect(buyerPage.getByText(/Unable to reach DryLeaf/)).toBeVisible()
    expect(originalKey).toBeTruthy()
    await buyerPage.unroute(`${live}/buyer/orders`)
    await buyerPage.reload()
    await expect(
      buyerPage.getByRole('link', { name: 'Shopping cart, 0 packs' }),
    ).toBeVisible()
    await fillDelivery()
    const replay = buyerPage.waitForResponse(
      (response) =>
        response.url() === `${live}/buyer/orders` &&
        response.request().method() === 'POST',
    )
    await buyerPage.getByRole('button', { name: 'Recover order' }).click()
    const response = await replay
    expect(response.status()).toBe(201)
    expect(response.request().headers()['idempotency-key']).toBe(originalKey)
    expect(response.request().headers()['idempotency-replay-only']).toBe('true')
    expect((await response.json()).id).toBe(orderId)
    await expect(buyerPage).toHaveURL(
      new RegExp(`/buyer/checkout/confirmation/${orderId}$`),
    )
    await expect(
      buyerPage.getByRole('heading', { name: `Order #${orderId} created` }),
    ).toBeVisible()
    await buyerPage.reload()
    await buyerPage.getByRole('link', { name: 'View order details' }).click()
    await expect(buyerPage).toHaveURL(new RegExp(`/buyer/orders/${orderId}$`))
    await buyerPage.getByRole('link', { name: 'Back to My Orders' }).click()
    await expect(
      buyerPage.getByRole('link', { name: 'View details' }),
    ).toHaveCount(1)
    await buyerPage.getByRole('link', { name: 'View details' }).click()
    const deducted = await request.get(`${live}/seller/products`, {
      headers: { Authorization: `Bearer ${sellerToken}` },
    })
    expect((await deducted.json()).items[0].stock_quantity).toBe(4)
    const persisted = execFileSync(python, [
      '../backend/tests/postgres_fullstack.py', '--probe', 'order', '--product-id', String(orderId),
    ], { encoding: 'utf8' })
    expect(JSON.parse(persisted)).toEqual({
      total_price: '25.00', currency: 'USD', payment_status: 'NOT_PAID',
      cart_count: 0, fulfillment_count: 1, item_count: 1, quantity: 2, stock_quantity: 4,
    })
    await expect(buyerPage.getByText('Order Test Recipient')).toBeVisible()
    await expect(
      buyerPage.getByText('Dried Pineapple', { exact: true }),
    ).toBeVisible()
    await expect(buyerPage.getByText('Test payment · Not paid')).toBeVisible()
    expect(
      await buyerPage.locator('html').evaluate((root) => root.scrollWidth),
    ).toBeLessThanOrEqual(390)

    await signIn(sellerPage, seller)
    await sellerPage
      .getByRole('navigation', { name: 'Seller workspace' })
      .getByRole('link', { name: 'Orders', exact: true })
      .click()
    await sellerPage.getByRole('link', { name: 'View details' }).click()
    await sellerPage.getByRole('button', { name: 'Confirm order' }).click()
    await expect(
      sellerPage.getByText('Fulfillment updated to Confirmed.'),
    ).toBeVisible()

    await buyerPage.getByRole('button', { name: 'Refresh status' }).click()
    await expect(buyerPage.locator('[aria-current="step"]')).toHaveText(
      'Confirmed',
    )
    await sellerPage.getByRole('button', { name: 'Cancel fulfillment' }).click()
    await sellerPage.getByRole('button', { name: 'Keep fulfillment' }).click()
    await sellerPage.getByRole('button', { name: 'Cancel fulfillment' }).click()
    await sellerPage
      .getByRole('button', { name: 'Confirm cancellation' })
      .click()
    await expect(
      sellerPage.getByText('Fulfillment updated to Cancelled.'),
    ).toBeVisible()

    await buyerPage.getByRole('button', { name: 'Refresh status' }).click()
    await expect(buyerPage.locator('.order-tracking')).toContainText(
      'Cancelled',
    )
    const product = await request.get(`${live}/seller/products`, {
      headers: { Authorization: `Bearer ${sellerToken}` },
    })
    expect((await product.json()).items[0].stock_quantity).toBe(6)
  } finally {
    await buyerPage.close()
    await sellerPage.close()
  }
})
