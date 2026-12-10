import { randomUUID } from 'node:crypto'
import { expect, test } from '@playwright/test'

const live = process.env.DRYLEAF_LIVE_API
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

test('buyer tracks a seller-confirmed order created over the checkout contract', async ({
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
    await buyerPage.getByRole('link', { name: 'My Orders' }).click()
    await expect(buyerPage.getByText('No orders to show.')).toBeVisible()
    const placed = await buyerPage.evaluate(
      async ({ api, productId, key }) => {
        const auth = {
          Authorization: `Bearer ${sessionStorage.getItem('dryleaf.access_token')}`,
          'Content-Type': 'application/json',
        }
        const cart = await fetch(`${api}/buyer/cart/items`, {
          method: 'POST',
          headers: auth,
          body: JSON.stringify({ product_id: productId, quantity: 2 }),
        })
        if (!cart.ok) throw new Error(`Cart request failed: ${cart.status}`)
        const response = await fetch(`${api}/buyer/orders`, {
          method: 'POST',
          headers: { ...auth, 'Idempotency-Key': key },
          body: JSON.stringify({
            payment_method: 'TEST_PAYMENT',
            delivery: {
              recipient_name: 'Order Test Recipient',
              phone: '0771234567',
              address_line_1: 'Test address',
              city: 'Matara',
              postal_code: '81000',
              country: 'Sri Lanka',
            },
          }),
        })
        return { status: response.status, body: await response.json() }
      },
      { api: live, productId, key: randomUUID() },
    )
    expect(placed.status).toBe(201)
    await buyerPage.reload()
    await buyerPage.getByRole('link', { name: 'View details' }).click()
    await expect(buyerPage).toHaveURL(
      new RegExp(`/buyer/orders/${placed.body.id}$`),
    )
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
