import { randomUUID } from 'node:crypto'
import { expect, test } from '@playwright/test'
import AxeBuilder from '@axe-core/playwright'

const api = process.env.DRYLEAF_LIVE_API
test.skip(
  !api || process.env.VITE_DATA_MODE !== 'api',
  'Requires the disposable API and API mode.',
)
test.use({ trace: 'off' })
function credentials(role, name) {
  return {
    name,
    role,
    email: randomUUID() + '@example.com',
    password: 'Test-' + randomUUID(),
  }
}
async function headers(request, account, register = true) {
  if (register)
    expect(
      (await request.post(api + '/auth/register', { data: account })).status(),
    ).toBe(201)
  const response = await request.post(api + '/auth/login', {
    data: { email: account.email, password: account.password },
  })
  expect(response.ok()).toBe(true)
  return { Authorization: 'Bearer ' + (await response.json()).access_token }
}
async function login(page, account) {
  await page.goto('/login')
  await page.getByLabel('Email address').fill(account.email)
  await page.getByLabel('Password', { exact: true }).fill(account.password)
  await page.getByRole('button', { name: 'Log in', exact: true }).click()
  await expect(page).toHaveURL(new RegExp('/' + account.role + '/dashboard$'))
}
test('seller publishes a first listing and fulfills a real customer order', async ({
  page,
  request,
  browser,
}, info) => {
  test.setTimeout(120000)
  const errors = []
  page.on('pageerror', (e) => errors.push(e.message))
  async function capture(name) {
    await page.evaluate(() => document.fonts.ready)
    for (const width of [390, 768, 1440]) {
      await page.setViewportSize({ width, height: width === 390 ? 844 : 960 })
      expect(
        await page.evaluate(() => document.documentElement.scrollWidth),
        name,
      ).toBeLessThanOrEqual(width)
      await page.screenshot({
        path: info.outputPath(name + '-' + width + '.png'),
        fullPage: true,
      })
    }
    expect(
      (
        await new AxeBuilder({ page })
          .withTags(['wcag2a', 'wcag2aa', 'wcag21aa'])
          .analyze()
      ).violations.map((v) => v.id),
      name,
    ).toEqual([])
  }
  const seller = credentials('seller', 'Hill Garden')
  await page.goto('/')
  await page
    .locator('.dl-hero')
    .getByRole('link', { name: 'Become a seller' })
    .click()
  await expect(page.getByLabel('Account role')).toHaveValue('seller')
  await page.getByLabel('Full name').fill(seller.name)
  await page.getByLabel('Email address').fill(seller.email)
  await page.getByLabel('Password', { exact: true }).fill(seller.password)
  await page.getByRole('button', { name: 'Create account' }).click()
  await expect(page.getByText('Account created. Please log in.')).toBeVisible()
  await login(page, seller)
  const first = page.getByRole('link', { name: 'Add your first product' })
  await expect(first).toBeVisible()
  await capture('onboarding')
  await page.setViewportSize({ width: 390, height: 844 })
  const menu = page.getByRole('button', { name: 'Menu', exact: true })
  await menu.focus()
  await page.keyboard.press('Enter')
  await expect(
    page.getByRole('navigation', { name: 'Seller workspace' }),
  ).toBeVisible()
  await page.screenshot({ path: info.outputPath('seller-navigation-390.png') })
  await page.keyboard.press('Escape')
  await expect(menu).toBeFocused()
  await first.click()
  await capture('add-product')
  await page.getByRole('button', { name: 'Create product' }).click()
  await expect(page.getByLabel('Product name')).toBeFocused()
  const listing = {
    name: 'Clove buds',
    category: 'Spices',
    pack_size: '100 g',
    origin: 'Kandy',
    price: '7.45',
    stock_quantity: 8,
    description: 'Whole dried cloves.',
  }
  for (const [label, key] of [
    ['Product name', 'name'],
    ['Description', 'description'],
    ['Category', 'category'],
    ['Price', 'price'],
    ['Stock quantity', 'stock_quantity'],
    ['Pack size', 'pack_size'],
    ['Origin', 'origin'],
  ])
    await page.getByLabel(label, { exact: true }).fill(String(listing[key]))
  await page.getByRole('button', { name: 'Create product' }).click()
  await expect(page.getByText('Product added.')).toBeVisible()
  const owner = await headers(request, seller, false)
  const owned = async () =>
    (
      await (
        await request.get(api + '/seller/products', { headers: owner })
      ).json()
    ).items
  const [product] = await owned()
  expect(product).toMatchObject({
    is_active: true,
    stock_quantity: 8,
    price: '7.45',
  })
  const pause = await request.post(api + '/seller/products', {
    headers: owner,
    data: { ...listing, name: 'Curry leaves', stock_quantity: 0 },
  })
  expect(pause.status()).toBe(201)
  const second = (await pause.json()).id
  await page.reload()
  await page.getByLabel('Show listings').selectOption('empty')
  await expect(
    page.getByRole('heading', { name: 'Curry leaves' }),
  ).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Clove buds' })).toHaveCount(0)
  page.once('dialog', (d) => d.accept())
  await page.getByRole('button', { name: 'Deactivate Curry leaves' }).click()
  await page.getByLabel('Show listings').selectOption('inactive')
  await page.getByLabel('Search listings').fill('curry')
  await expect(page.getByText('1 of 2 shown')).toBeVisible()
  await capture('filtered-products')
  await page.getByRole('button', { name: 'Reset filters' }).click()
  await expect(page.getByText('2 of 2 shown')).toBeVisible()
  await capture('products')
  await page.getByRole('link', { name: 'Edit Clove buds' }).click()
  await page.reload()
  await expect(page.getByLabel('Stock quantity')).toHaveAttribute(
    'readonly',
    '',
  )
  await capture('edit-product')
  await page.getByLabel('Price', { exact: true }).fill('8.25')
  await page.getByRole('button', { name: 'Save changes' }).click()
  await expect(page.getByText('Product updated.')).toBeVisible()
  expect((await owned()).find((p) => p.id === product.id)).toMatchObject({
    price: '8.25',
    stock_quantity: 8,
  })
  expect((await owned()).find((p) => p.id === second).is_active).toBe(false)

  const buyer = credentials('buyer', 'Pantry Customer')
  const shopper = await browser.newPage({ baseURL: info.project.use.baseURL })
  await shopper.goto('/register')
  await expect(shopper.getByLabel('Account role')).toHaveValue('buyer')
  await shopper.getByLabel('Full name').fill(buyer.name)
  await shopper.getByLabel('Email address').fill(buyer.email)
  await shopper.getByLabel('Password', { exact: true }).fill(buyer.password)
  await shopper.getByRole('button', { name: 'Create account' }).click()
  await expect(
    shopper.getByText('Account created. Please log in.'),
  ).toBeVisible()
  await login(shopper, buyer)
  const buyerHeaders = await headers(request, buyer, false)
  const other = await headers(request, credentials('seller', 'Orchard Garden'))
  const fruit = await request.post(api + '/seller/products', {
    headers: other,
    data: { ...listing, name: 'Dried mango' },
  })
  expect(fruit.status()).toBe(201)
  const fruitId = (await fruit.json()).id
  async function purchase(ids) {
    for (const id of ids)
      expect(
        (
          await request.post(api + '/buyer/cart/items', {
            headers: buyerHeaders,
            data: { product_id: id, quantity: 1 },
          })
        ).status(),
      ).toBe(201)
    const response = await request.post(api + '/buyer/orders', {
      headers: { ...buyerHeaders, 'Idempotency-Key': randomUUID() },
      data: {
        payment_method: 'TEST_PAYMENT',
        delivery: {
          recipient_name: 'Pantry Customer',
          phone: '0771234567',
          address_line_1: '12 Test Road',
          city: 'Matara',
          postal_code: '81000',
          country: 'Sri Lanka',
        },
      },
    })
    expect(response.status()).toBe(201)
    return response.json()
  }
  const order = await purchase([product.id, fruitId])
  await shopper.goto('/products?search=Clove%20buds')
  await shopper.locator(`a[href="/products/${product.id}"]`).first().click()
  await shopper
    .getByRole('button', { name: 'Add to cart', exact: true })
    .click()
  await shopper.getByRole('link', { name: 'View cart', exact: true }).click()
  await shopper.getByLabel('Quantity', { exact: true }).fill('2')
  await shopper.getByRole('button', { name: 'Update', exact: true }).click()
  await expect(shopper.getByText(/Total \(2 packs\).*16.50/)).toBeVisible()
  await shopper.getByRole('link', { name: 'Proceed to checkout' }).click()
  for (const [label, value] of [
    ['Recipient name', buyer.name],
    ['Phone', '0771234567'],
    ['Address line 1', '12 Test Road'],
    ['City', 'Matara'],
    ['Postal code', '81000'],
    ['Country', 'Sri Lanka'],
  ])
    await shopper.getByLabel(label, { exact: true }).fill(value)
  const submitted = shopper.waitForResponse(
    (r) => r.url() === api + '/buyer/orders' && r.request().method() === 'POST',
  )
  await shopper.getByRole('button', { name: 'Confirm order' }).click()
  const receipt = await submitted
  expect(receipt.status()).toBe(201)
  const another = await receipt.json()
  const persisted = await request.get(api + '/buyer/orders/' + another.id, {
    headers: buyerHeaders,
  })
  expect(await persisted.json()).toMatchObject({
    total_price: '16.50',
    currency: 'USD',
    payment_status: 'NOT_PAID',
    fulfillments: [{ id: another.fulfillments[0].id }],
  })
  expect((await owned()).find((p) => p.id === product.id).stock_quantity).toBe(
    5,
  )
  const cleared = await request.get(api + '/buyer/cart', {
    headers: buyerHeaders,
  })
  expect((await cleared.json()).items).toEqual([])
  await shopper.close()
  const id = order.fulfillments.find(
    (f) => f.seller_id === product.seller_id,
  ).id
  const isolated = order.fulfillments.find((f) => f.id !== id)
  expect(
    (
      await request.get(api + '/seller/orders/' + id, { headers: other })
    ).status(),
  ).toBe(404)
  expect(
    (
      await request.patch(api + '/seller/orders/' + id + '/status', {
        headers: other,
        data: { status: 'CONFIRMED' },
      })
    ).status(),
  ).toBe(404)
  expect(
    (
      await request.patch(api + '/seller/orders/' + id + '/status', {
        headers: owner,
        data: { status: 'DELIVERED' },
      })
    ).status(),
  ).toBe(409)
  await page.goto('/seller/dashboard')
  await expect(page.getByText('2 pending fulfillments')).toBeVisible()
  for (const [label, n] of [
    ['Total products', 2],
    ['Active listings', 1],
    ['Inactive listings', 1],
    ['Out of stock', 1],
  ])
    await expect(
      page.getByText(label, { exact: true }).locator('+ dd'),
    ).toHaveText(String(n))
  await expect(
    page.getByText('Fulfillment #' + isolated.id, { exact: true }),
  ).toHaveCount(0)
  await capture('dashboard')
  await page.getByRole('link', { name: 'Manage fulfillments' }).click()
  await page.getByLabel('Fulfillment status').selectOption('PENDING')
  await expect(page.locator('.order-card')).toHaveCount(2)
  await capture('fulfillments')
  await page
    .locator('.order-card')
    .filter({
      has: page.getByRole('heading', {
        name: 'Fulfillment #' + id,
        exact: true,
      }),
    })
    .getByRole('link', { name: 'View details' })
    .click()
  await expect(
    page.getByText('Pantry Customer', { exact: false }).first(),
  ).toBeVisible()
  await capture('fulfillment-detail')
  for (const [action, status] of [
    ['Confirm order', 'Confirmed'],
    ['Start processing', 'Processing'],
    ['Mark shipped', 'Shipped'],
    ['Mark delivered', 'Delivered'],
  ]) {
    await page.getByRole('button', { name: action, exact: true }).click()
    await expect(
      page.getByText('Fulfillment updated to ' + status + '.'),
    ).toBeVisible()
  }
  await page.goto('/seller/orders/' + another.fulfillments[0].id)
  const cancel = page.getByRole('button', {
    name: 'Cancel fulfillment',
    exact: true,
  })
  await cancel.click()
  await expect(
    page.getByRole('button', { name: 'Keep fulfillment' }),
  ).toBeFocused()
  await capture('cancel-dialog')
  await page.keyboard.press('Escape')
  await expect(cancel).toBeFocused()
  await cancel.click()
  await page.getByRole('button', { name: 'Confirm cancellation' }).click()
  await expect(
    page.getByText('Fulfillment updated to Cancelled.'),
  ).toBeVisible()
  expect((await owned()).find((p) => p.id === product.id).stock_quantity).toBe(
    7,
  )
  const customer = await browser.newPage({ baseURL: info.project.use.baseURL })
  try {
    await login(customer, buyer)
    await customer.goto('/buyer/orders/' + order.id)
    await expect(customer.locator('.order-tracking')).toHaveCount(2)
    await expect(
      customer.locator('.order-progress [aria-current="step"]'),
    ).toHaveText(['Delivered', 'Pending'])
    await customer.goto('/buyer/orders/' + another.id)
    await expect(customer.locator('.order-tracking')).toContainText('Cancelled')
  } finally {
    await customer.close()
  }
  expect(errors).toEqual([])
})
