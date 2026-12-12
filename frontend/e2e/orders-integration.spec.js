import { randomUUID } from 'node:crypto'
import { execFileSync } from 'node:child_process'
import { expect, test } from '@playwright/test'

const live = process.env.DRYLEAF_LIVE_API
const python = process.env.DRYLEAF_PG_PYTHON
if (
  live &&
  (!python ||
    process.env.VITE_DATA_MODE !== 'api' ||
    process.env.VITE_API_URL !== live)
) {
  throw new Error(
    'Live order tests require the PostgreSQL runner and explicit API mode.',
  )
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

async function fillDelivery(page) {
  for (const [label, value] of [
    ['Recipient name', 'Order Test Recipient'],
    ['Phone', '0771234567'],
    ['Address line 1', 'Test address'],
    ['City', 'Matara'],
    ['Postal code', '81000'],
    ['Country', 'Sri Lanka'],
  ]) {
    await page.getByLabel(label, { exact: true }).fill(value)
  }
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
  const nextItem = await request.post(`${live}/seller/products`, {
    headers: { Authorization: `Bearer ${sellerToken}` },
    data: {
      name: 'Dried Mango for next checkout',
      description: 'USD-denominated test product for a separate cart',
      category: 'Fruit',
      pack_size: '100 g',
      price: '7.45',
      stock_quantity: 9,
      origin: 'Sri Lanka',
    },
  })
  expect(nextItem.status()).toBe(201)
  const nextItemId = (await nextItem.json()).id

  const buyerPage = await browser.newPage({
    baseURL,
    viewport: { width: 390, height: 844 },
  })
  const sellerPage = await browser.newPage({ baseURL })
  try {
    await signIn(buyerPage, buyer)
    const [catalogueResponse] = await Promise.all([
      buyerPage.waitForResponse((response) => {
        const url = new URL(response.url())
        return (
          url.origin === live &&
          url.pathname === '/products' &&
          url.searchParams.get('search') === 'Dried Pineapple' &&
          response.request().method() === 'GET' &&
          response.ok()
        )
      }),
      buyerPage.goto('/products?search=Dried+Pineapple'),
    ])
    const catalogue = await catalogueResponse.json()
    expect(catalogue.items).toEqual(
      expect.arrayContaining([expect.objectContaining({ id: productId })]),
    )
    await expect(
      buyerPage.locator(`a[href="/products/${productId}"]`).first(),
    ).toBeVisible()
    await buyerPage.getByRole('button', { name: 'Menu', exact: true }).click()
    await buyerPage
      .getByRole('link', { name: 'My orders', exact: true })
      .click()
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
    await fillDelivery(buyerPage)
    await buyerPage.getByRole('button', { name: 'Confirm order' }).click()
    await expect(buyerPage.getByText(/Unable to reach DryLeaf/)).toBeVisible()
    expect(originalKey).toBeTruthy()
    await buyerPage.unroute(`${live}/buyer/orders`)
    await buyerPage.reload()
    await expect(
      buyerPage.getByRole('link', { name: 'Shopping cart, 0 packs' }),
    ).toBeVisible()
    await buyerPage.goto(`/products/${nextItemId}`)
    await buyerPage
      .getByRole('button', { name: 'Add to cart', exact: true })
      .click()
    await buyerPage.getByRole('link', { name: 'View cart' }).click()
    await expect(
      buyerPage.getByText(/Total \(1 pack\).*7\.45 USD/),
    ).toBeVisible()
    await buyerPage.getByRole('link', { name: 'Recover checkout' }).click()
    await expect(
      buyerPage.getByRole('button', { name: 'Confirm order' }),
    ).toHaveCount(0)
    await buyerPage.reload()
    await fillDelivery(buyerPage)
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
    const buyerToken = await buyerPage.evaluate(() =>
      sessionStorage.getItem('dryleaf.access_token'),
    )
    const replayOptions = {
      headers: {
        Authorization: `Bearer ${buyerToken}`,
        'Idempotency-Key': originalKey,
        'Idempotency-Replay-Only': 'true',
      },
      data: response.request().postDataJSON(),
    }
    const repeated = await request.post(`${live}/buyer/orders`, replayOptions)
    expect(repeated.status()).toBe(201)
    expect((await repeated.json()).id).toBe(orderId)
    const otherBuyer = await createAccount(request, 'buyer')
    const otherLogin = await request.post(`${live}/auth/login`, {
      data: { email: otherBuyer.email, password: otherBuyer.password },
    })
    expect(otherLogin.status()).toBe(200)
    const foreignReplay = await request.post(`${live}/buyer/orders`, {
      ...replayOptions,
      headers: {
        ...replayOptions.headers,
        Authorization: `Bearer ${(await otherLogin.json()).access_token}`,
      },
    })
    expect(foreignReplay.status()).toBe(404)
    const unchangedCart = await request.get(`${live}/buyer/cart`, {
      headers: { Authorization: `Bearer ${buyerToken}` },
    })
    expect((await unchangedCart.json()).items).toMatchObject([
      { product_id: nextItemId, quantity: 1 },
    ])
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
    expect((await deducted.json()).items).toEqual(
      expect.arrayContaining([
        expect.objectContaining({ id: productId, stock_quantity: 4 }),
        expect.objectContaining({ id: nextItemId, stock_quantity: 9 }),
      ]),
    )
    const persisted = execFileSync(
      python,
      [
        '../backend/tests/postgres_fullstack.py',
        '--probe',
        'order',
        '--product-id',
        String(orderId),
      ],
      { encoding: 'utf8' },
    )
    expect(JSON.parse(persisted)).toEqual({
      total_price: '25.00',
      currency: 'USD',
      payment_status: 'NOT_PAID',
      cart_count: 1,
      fulfillment_count: 1,
      item_count: 1,
      quantity: 2,
      stock_quantity: 4,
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
      .getByRole('link', { name: 'Fulfillments', exact: true })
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
    expect((await product.json()).items).toEqual(
      expect.arrayContaining([
        expect.objectContaining({ id: productId, stock_quantity: 6 }),
        expect.objectContaining({ id: nextItemId, stock_quantity: 9 }),
      ]),
    )
  } finally {
    await buyerPage.close()
    await sellerPage.close()
  }
})

test('buyer explicitly places a new order after replay finds no committed order', async ({
  page,
  request,
}) => {
  const buyer = await createAccount(request, 'buyer')
  const seller = await createAccount(request, 'seller')
  await signIn(page, seller)
  await page.getByRole('link', { name: 'Add Product', exact: true }).click()
  await expect(
    page.getByLabel('Price', { exact: true }),
  ).toHaveAccessibleDescription('Enter the price per pack in USD.')
  const name = `Dried Banana ${randomUUID().slice(0, 8)}`
  for (const [label, value] of [
    ['Product name', name],
    ['Description', 'Synthetic marketplace smoke product'],
    ['Category', 'Fruit'],
    ['Pack size', '100 g'],
    ['Price', '7.45'],
    ['Stock quantity', '8'],
    ['Origin', 'Sri Lanka'],
  ]) {
    await page.getByLabel(label, { exact: true }).fill(value)
  }
  const createdResponse = page.waitForResponse(
    (response) =>
      response.url() === `${live}/seller/products` &&
      response.request().method() === 'POST',
  )
  await page.getByRole('button', { name: 'Create product' }).click()
  const created = await createdResponse
  expect(created.status()).toBe(201)
  const productId = (await created.json()).id
  await expect(page.getByText('Price 7.45 USD', { exact: true })).toBeVisible()
  await page.getByRole('button', { name: /sign out|log out/i }).click()
  await signIn(page, buyer)
  await page.goto(`/products?search=${encodeURIComponent(name)}`)
  await expect(page.locator('.product-card')).toContainText('7.45 USD')
  await page.getByRole('link', { name, exact: true }).click()
  await expect(page).toHaveURL(new RegExp(`/products/${productId}$`))
  await expect(
    page.getByText('7.45 USD / 100 g', { exact: true }),
  ).toBeVisible()
  await page.getByRole('button', { name: 'Add to cart', exact: true }).click()
  await page.getByRole('link', { name: 'View cart' }).click()
  await page.getByRole('spinbutton', { name: 'Quantity' }).fill('3')
  const update = page.waitForResponse(
    (response) =>
      response.url().startsWith(`${live}/buyer/cart/items/`) &&
      response.request().method() === 'PATCH',
  )
  await page.getByRole('button', { name: 'Update', exact: true }).click()
  const updated = await update
  expect(updated.status()).toBe(200)
  expect(updated.request().postDataJSON()).toEqual({ quantity: 3 })
  await expect(page.getByText(/Total \(3 packs\).*22\.35 USD/)).toBeVisible()
  await expect(page.getByText('100 g · 7.45 USD per pack')).toBeVisible()
  await expect(page.getByText(/Subtotal 22\.35 USD/)).toBeVisible()
  await page.getByRole('link', { name: 'Proceed to checkout' }).click()
  await expect(page.getByText(/Total \(3 packs\).*22\.35 USD/)).toBeVisible()
  await fillDelivery(page)
  let lostKey
  await page.route(`${live}/buyer/orders`, async (route) => {
    lostKey = route.request().headers()['idempotency-key']
    await route.abort()
  })
  await page.getByRole('button', { name: 'Confirm order' }).click()
  await expect(page.getByText(/Unable to reach DryLeaf/)).toBeVisible()
  await page.unroute(`${live}/buyer/orders`)
  const noOrder = page.waitForResponse(
    (response) =>
      response.url() === `${live}/buyer/orders` &&
      response.request().method() === 'POST',
  )
  await page.getByRole('button', { name: 'Recover order' }).click()
  const replay = await noOrder
  expect(replay.status()).toBe(404)
  expect(replay.request().headers()['idempotency-key']).toBe(lostKey)
  expect(replay.request().headers()['idempotency-replay-only']).toBe('true')
  await expect(
    page.getByText('No order was placed for this checkout'),
  ).toBeVisible()
  await expect(page.getByText(/Total \(3 packs\).*22\.35 USD/)).toBeVisible()
  await fillDelivery(page)
  const normalCheckout = page.waitForResponse(
    (response) =>
      response.url() === `${live}/buyer/orders` &&
      response.request().method() === 'POST',
  )
  await page.getByRole('button', { name: 'Confirm order' }).click()
  const placed = await normalCheckout
  expect(placed.status()).toBe(201)
  expect(placed.request().headers()['idempotency-key']).not.toBe(lostKey)
  expect(placed.request().headers()['idempotency-replay-only']).toBeUndefined()
  const order = await placed.json()
  await expect(
    page.getByRole('heading', { name: `Order #${order.id} created` }),
  ).toBeVisible()
  await expect(page.getByText(/Order total USD\s*22\.35/)).toBeVisible()
  if (await page.getByRole('button', { name: 'Menu', exact: true }).isVisible())
    await page.getByRole('button', { name: 'Menu', exact: true }).click()
  await page.getByRole('link', { name: 'My orders', exact: true }).click()
  await expect(page.getByText(/USD\s*22\.35/)).toBeVisible()
  const persisted = execFileSync(
    python,
    [
      '../backend/tests/postgres_fullstack.py',
      '--probe',
      'order',
      '--product-id',
      String(order.id),
    ],
    { encoding: 'utf8' },
  )
  expect(JSON.parse(persisted)).toEqual({
    total_price: '22.35',
    currency: 'USD',
    payment_status: 'NOT_PAID',
    cart_count: 0,
    fulfillment_count: 1,
    item_count: 1,
    quantity: 3,
    stock_quantity: 5,
  })
  await page.getByRole('button', { name: /sign out|log out/i }).click()
  await signIn(page, seller)
  await page.setViewportSize({ width: 390, height: 844 })
  const workspace = page.getByRole('navigation', { name: 'Seller workspace' })
  const fulfillmentLink = workspace.getByRole('link', {
    name: 'Fulfillments',
    exact: true,
  })
  await expect(page.getByRole('heading', { name: 'Inventory' })).toBeVisible()
  await expect(
    page.getByRole('link', { name: 'Manage fulfillments', exact: true }),
  ).toHaveAttribute('href', '/seller/orders')
  await page.getByRole('button', { name: 'Menu', exact: true }).click()
  await expect(fulfillmentLink).toHaveAttribute('href', '/seller/orders')
  await workspace.getByRole('link', { name: 'Add Product' }).focus()
  await page.keyboard.press('Tab')
  await expect(fulfillmentLink).toBeFocused()
  await page.keyboard.press('Enter')
  await page.getByRole('button', { name: 'Menu', exact: true }).click()
  await expect(fulfillmentLink).toHaveAttribute('aria-current', 'page')
  await page.keyboard.press('Escape')
  await page.getByRole('link', { name: 'View details' }).click()
  await page.getByRole('button', { name: 'Menu', exact: true }).click()
  await expect(fulfillmentLink).toHaveAttribute('aria-current', 'location')
  await page.keyboard.press('Escape')
  await expect(page.getByText(/USD\s*7\.45/)).toBeVisible()
  await expect(page.getByText(/USD\s*22\.35/).first()).toBeVisible()
  await page.getByRole('button', { name: 'Confirm order' }).click()
  await expect(
    page.getByText('Fulfillment updated to Confirmed.'),
  ).toBeVisible()
  await page.getByRole('button', { name: /sign out|log out/i }).click()
  await signIn(page, buyer)
  await page.goto('/seller/orders')
  await expect(page).toHaveURL(/\/buyer\/dashboard$/)
  await page.goto(`/buyer/orders/${order.id}`)
  await expect(page.locator('[aria-current="step"]')).toHaveText('Confirmed')
  await expect(page.getByText(/USD\s*22\.35/).first()).toBeVisible()
})
