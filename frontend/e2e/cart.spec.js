import { expect, test } from '@playwright/test'

test.skip(process.env.VITE_DATA_MODE !== 'api', 'Requires API data mode.')

test('buyer adds a product and reviews cart and checkout on a phone', async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await page.addInitScript(() => {
    sessionStorage.setItem('dryleaf.access_token', 'isolated-cart-session')
  })
  const product = {
    id: 7,
    name: 'Cinnamon quills',
    description: 'Dried spice',
    category: 'Spices',
    seller: { name: 'Example seller' },
    origin: 'Sri Lanka',
    price: '12.50',
    pack_size: '100 g',
    stock_quantity: 5,
    is_active: true,
  }
  let quantity = 0
  const api = process.env.VITE_API_URL || 'http://127.0.0.1:8000'
  await page.route(api + '/**', async (route) => {
    const request = route.request()
    const path = new URL(request.url()).pathname
    expect(request.headers().authorization).toBe('Bearer isolated-cart-session')
    if (path === '/auth/me')
      return route.fulfill({ json: { id: 1, role: 'buyer' } })
    if (path === '/products/7') return route.fulfill({ json: product })
    if (path === '/buyer/cart/items') {
      expect(request.postDataJSON()).toEqual({ product_id: 7, quantity: 2 })
      quantity = 2
      return route.fulfill({ status: 201, json: { id: 9, quantity } })
    }
    if (path === '/buyer/cart') {
      const subtotal = quantity ? '25.00' : '0.00'
      return route.fulfill({
        json: {
          items: quantity
            ? [
                {
                  id: 9,
                  product,
                  quantity,
                  unit_price: product.price,
                  subtotal,
                },
              ]
            : [],
          total_quantity: quantity,
          total_price: subtotal,
        },
      })
    }
    return route.abort()
  })
  await page.goto('/products/7')
  await page.getByRole('button', { name: 'Increase quantity' }).click()
  await page.getByRole('button', { name: 'Add to cart' }).click()
  await page.getByRole('link', { name: 'View cart' }).click()
  await expect(page.getByText('Total (2 packs) · 25.00')).toBeVisible()
  await expect(
    page.getByRole('link', { name: 'Shopping cart, 2 packs' }),
  ).toBeVisible()
  await page.getByRole('link', { name: 'Proceed to checkout' }).click()
  await expect(page.getByRole('heading', { name: 'Checkout' })).toBeVisible()
  await expect(page.getByText(/Test payment is simulated/)).toBeVisible()
  await expect(
    page.getByRole('textbox', { name: 'Recipient name' }),
  ).toBeEditable()
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(390)

  product.is_active = false
  await page.getByRole('link', { name: 'Back to cart' }).click()
  await expect(
    page.getByText('This product is no longer available.'),
  ).toBeVisible()
  await expect(
    page.getByRole('link', { name: 'Proceed to checkout' }),
  ).toHaveCount(0)
})
