import { randomUUID } from 'node:crypto'
import { expect, test } from '@playwright/test'
import AxeBuilder from '@axe-core/playwright'

const api = process.env.DRYLEAF_LIVE_API
test.skip(
  !api || process.env.VITE_DATA_MODE !== 'api',
  'Requires an isolated live API in API mode.',
)
test.use({ trace: 'off' })

async function account(request, role, name) {
  const email = randomUUID() + '@example.com'
  const password = 'Test-' + randomUUID()
  const created = await request.post(api + '/auth/register', {
    data: { role, name, email, password },
  })
  expect(created.status()).toBe(201)
  const res = await request.post(api + '/auth/login', {
    data: { email, password },
  })
  expect(res.ok()).toBe(true)
  return {
    email,
    password,
    headers: { Authorization: 'Bearer ' + (await res.json()).access_token },
  }
}

test('buyer shops, recovers a submitted order and tracks two sellers', async ({
  page,
  request,
}, info) => {
  test.setTimeout(120000)
  const buyer = await account(request, 'buyer', 'Pantry Shopper')
  const sellers = []
  const products = []
  const category = 'Pantry ' + randomUUID().slice(0, 8)
  const invalidImage = new URL(
    '/test-fixtures/buyer-journey-photo',
    info.project.use.baseURL,
  ).href
  await page.route(invalidImage, (route) =>
    route.fulfill({ contentType: 'image/png', body: 'invalid image' }),
  )
  for (const [name, sellerName] of [
    ['Cinnamon bark', 'Spice garden'],
    ['Dried pineapple', 'Orchard foods'],
  ]) {
    const seller = await account(request, 'seller', sellerName)
    sellers.push(seller)
    const res = await request.post(api + '/seller/products', {
      headers: seller.headers,
      data: {
        name,
        category,
        image_url: sellers.length === 1 ? invalidImage : null,
        description: 'Dried and packed in small batches.',
        price: '10.00',
        stock_quantity: 8,
        pack_size: '150 g',
        origin: 'Matale',
        ingredients: name,
      },
    })
    expect(res.status()).toBe(201)
    products.push(await res.json())
  }
  const runtimeErrors = []
  page.on('pageerror', (e) => runtimeErrors.push(e.message))
  async function capture(screen) {
    await page.evaluate(() => document.fonts.ready)
    for (const width of [390, 768, 1440]) {
      await page.setViewportSize({ width, height: width === 390 ? 844 : 960 })
      expect(
        await page.evaluate(() => document.documentElement.scrollWidth),
        screen,
      ).toBeLessThanOrEqual(width)
      await page.screenshot({
        path: info.outputPath(screen + '-' + width + '.png'),
        fullPage: true,
      })
    }
    const audit = await new AxeBuilder({ page })
      .withTags(['wcag2a', 'wcag2aa', 'wcag21aa'])
      .analyze()
    expect(
      audit.violations.map((v) => v.id),
      screen,
    ).toEqual([])
  }
  await page.goto('/login')
  await page.getByLabel('Email address').fill(buyer.email)
  await page.getByLabel('Password', { exact: true }).fill(buyer.password)
  await page.getByRole('button', { name: 'Log in', exact: true }).click()
  await expect(page.getByText('0 orders in total')).toBeVisible()
  await expect(
    page.getByRole('heading', { name: 'Welcome, Pantry Shopper' }),
  ).toBeVisible()
  await page.getByRole('link', { name: 'Continue shopping' }).click()
  await page.setViewportSize({ width: 390, height: 844 })
  const toggle = page.getByRole('button', { name: 'Filters', exact: true })
  await expect(toggle).toHaveAttribute('aria-expanded', 'false')
  await toggle.focus()
  await page.keyboard.press('Enter')
  await page.getByLabel('Category name').fill(category)
  await page.getByRole('button', { name: 'Apply filters' }).click()
  await expect(toggle).toBeFocused()
  await expect(page.locator('.product-card')).toHaveCount(2)
  await capture('catalogue')
  await page.getByRole('link', { name: 'View product: Cinnamon bark' }).click()
  await expect(
    page.getByText(/Allergen information has not been supplied/),
  ).toBeVisible()
  await expect(
    page
      .locator('.detail-gallery')
      .getByRole('img', { name: /photograph not available/ }),
  ).toBeVisible()
  await capture('product-details')
  await page.getByRole('button', { name: 'Increase quantity' }).click()
  await page.getByRole('button', { name: 'Add to cart', exact: true }).click()
  await page
    .getByRole('link', { name: 'Continue shopping', exact: true })
    .click()
  await page
    .getByRole('link', { name: 'View product: Dried pineapple' })
    .click()
  await page.getByRole('button', { name: 'Add to cart', exact: true }).click()
  await page.getByRole('link', { name: 'View cart', exact: true }).click()
  await expect(page.getByText(/Total \(3 packs\).*30.00/)).toBeVisible()
  const otherQuantity = page
    .getByRole('article')
    .filter({ hasText: 'Dried pineapple' })
    .getByLabel('Quantity')
  await otherQuantity.fill('4')
  const firstLine = page
    .getByRole('article')
    .filter({ hasText: 'Cinnamon bark' })
  await firstLine.getByLabel('Quantity').fill('3')
  await firstLine.getByRole('button', { name: 'Update', exact: true }).click()
  await expect(page.getByText(/Total \(4 packs\).*40.00/)).toBeVisible()
  await expect(otherQuantity).toHaveValue('4')
  await otherQuantity.fill('1')
  await capture('cart')
  await page.getByRole('link', { name: 'Proceed to checkout' }).click()
  await expect(page.getByLabel('Recipient name')).toBeEditable()
  await capture('checkout')
  async function delivery() {
    for (const [label, value] of [
      ['Recipient name', 'Pantry Shopper'],
      ['Phone', '0771234567'],
      ['Address line 1', 'Test Road 12'],
      ['City', 'Matara'],
      ['Postal code', '81000'],
      ['Country', 'Sri Lanka'],
    ])
      await page.getByLabel(label, { exact: true }).fill(value)
  }
  let id, key
  await page.route(api + '/buyer/orders', async (route) => {
    if (route.request().method() !== 'POST') return route.continue()
    key = route.request().headers()['idempotency-key']
    const res = await route.fetch()
    expect(res.status()).toBe(201)
    id = (await res.json()).id
    await route.abort()
  })
  await delivery()
  await page.getByRole('button', { name: 'Confirm order' }).click()
  await expect(page.getByText(/Unable to reach DryLeaf/)).toBeVisible()
  await expect(
    page.getByRole('heading', { name: 'Recover previous checkout' }),
  ).toBeVisible()
  await page.unroute(api + '/buyer/orders')
  const newCart = await request.post(api + '/buyer/cart/items', {
    headers: buyer.headers,
    data: { product_id: products[0].id, quantity: 1 },
  })
  expect(newCart.status()).toBe(201)
  await page.reload()
  await expect(page.getByText(/Total \(1 packs?\).*10.00/)).toBeVisible()
  await expect(page.getByRole('button', { name: 'Confirm order' })).toHaveCount(
    0,
  )
  await capture('checkout-recovery')
  await delivery()
  const replay = page.waitForResponse(
    (r) => r.url() === api + '/buyer/orders' && r.request().method() === 'POST',
  )
  await page.getByRole('button', { name: 'Recover order' }).click()
  const response = await replay
  expect(response.request().headers()['idempotency-key']).toBe(key)
  expect(response.request().headers()['idempotency-replay-only']).toBe('true')
  expect((await response.json()).id).toBe(id)
  await expect(
    page.getByRole('heading', { name: 'Order #' + id + ' created' }),
  ).toBeVisible()
  await page.reload()
  await expect(page.getByText(/NOT_PAID/)).toBeVisible()
  await capture('confirmation')
  await page.getByRole('link', { name: 'Go to My orders' }).click()
  await expect(
    page.getByRole('heading', { name: 'Order #' + id }),
  ).toBeVisible()
  await capture('orders')
  const order = await (
    await request.get(api + '/buyer/orders/' + id, { headers: buyer.headers })
  ).json()
  expect(order.fulfillments).toHaveLength(2)
  expect(order.total_price).toBe('40.00')
  for (const [i, seller] of sellers.entries()) {
    const fulfillment = order.fulfillments.find(
      (f) => f.seller_id === products[i].seller_id,
    )
    for (const status of i
      ? ['CANCELLED']
      : ['CONFIRMED', 'PROCESSING', 'SHIPPED', 'DELIVERED']) {
      const change = await request.patch(
        api + '/seller/orders/' + fulfillment.id + '/status',
        { headers: seller.headers, data: { status } },
      )
      expect(change.ok()).toBe(true)
    }
  }
  await page.getByRole('link', { name: 'View details' }).click()
  await expect(
    page.getByText('Partially cancelled', { exact: true }),
  ).toBeVisible()
  await expect(page.locator('.order-tracking')).toHaveCount(2)
  await expect(
    page.locator('.order-progress [aria-current="step"]'),
  ).toHaveText('Delivered')
  await capture('tracking')
  await page.getByRole('link', { name: 'Overview', exact: true }).click()
  await expect(page.getByText('1 order in total')).toBeVisible()
  await expect(page.getByText('1 product line · 1 pack')).toBeVisible()
  await expect(
    page.getByRole('link', { name: 'Order #' + id }),
  ).toHaveAttribute('href', '/buyer/orders/' + id)
  await capture('dashboard')
  expect(runtimeErrors).toEqual([])
})
