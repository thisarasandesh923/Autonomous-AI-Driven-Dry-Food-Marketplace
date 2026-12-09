import { execFileSync, spawn } from 'node:child_process'
import { createHmac, randomUUID } from 'node:crypto'
import { once } from 'node:events'
import { expect, test } from '@playwright/test'

const live = process.env.DRYLEAF_LIVE_API
const python = process.env.DRYLEAF_PG_PYTHON
const origin = 'http://127.0.0.1:55173'
const probeArgs = (mode, id) => [
  '../backend/tests/postgres_fullstack.py',
  '--probe',
  mode,
  '--product-id',
  String(id),
]
const stored = (id) =>
  JSON.parse(execFileSync(python, probeArgs('read', id), { encoding: 'utf8' }))
test.skip(
  !python || !live,
  'Requires the verified PostgreSQL full-stack runner.',
)

const productBody = {
  name: 'Dried pineapple',
  category: 'Fruit',
  pack_size: '250 g',
  origin: 'Matale',
  price: '12.50',
  stock_quantity: 6,
  description: 'Synthetic product for PostgreSQL verification',
  ingredients: 'Pineapple',
}

function account(role = 'seller') {
  return {
    name: `Synthetic ${role}`,
    role,
    email: `${role}-${randomUUID()}@example.com`,
    password: `Test-${randomUUID()}!`,
  }
}

async function signIn(page, user) {
  await page.goto('/login')
  await page.getByLabel('Email address').fill(user.email)
  await page.getByLabel('Password', { exact: true }).fill(user.password)
  await page.getByRole('button', { name: 'Log in', exact: true }).click()
  await expect(page).toHaveURL(new RegExp(`/${user.role}/dashboard$`))
}

async function apiAccount(request, role) {
  const user = account(role)
  const registration = await request.post(`${live}/auth/register`, {
    data: user,
  })
  expect(registration.status()).toBe(201)
  const login = await request.post(`${live}/auth/login`, {
    data: { email: user.email, password: user.password },
  })
  expect(login.status()).toBe(200)
  const session = await login.json()
  return {
    user: session.user,
    headers: { Authorization: `Bearer ${session.access_token}` },
  }
}

async function createProduct(request, headers) {
  const response = await request.post(`${live}/seller/products`, {
    headers,
    data: productBody,
  })
  expect(response.status()).toBe(201)
  return response.json()
}

async function checkResponsive(page, heading) {
  await expect(
    page.getByRole('heading', { name: heading, exact: true }),
  ).toBeVisible()
  const nav = page.getByRole('navigation', { name: 'Seller workspace' })
  for (const width of [390, 768, 1440]) {
    await page.setViewportSize({ width, height: 1000 })
    expect(
      await page.locator('html').evaluate((root) => root.scrollWidth),
    ).toBeLessThanOrEqual(width)
    expect(
      await nav.evaluate(
        (element) => element.scrollWidth <= element.clientWidth,
      ),
    ).toBe(true)
    await expect(nav.getByRole('link', { name: 'Add Product' })).toBeVisible()
  }
}

test('seller UI persists creation, edits and both availability states in PostgreSQL', async ({
  page,
}, info) => {
  const errors = []
  page.on('pageerror', (error) => errors.push(error.message))
  page.on('console', (message) => {
    if (message.type() !== 'error') return
    const url = message.location().url
    const missingFavicon =
      url === `${origin}/favicon.ico` && message.text().includes('404')
    if (!missingFavicon) errors.push(`${url}: ${message.text()}`)
  })
  const user = account()
  await page.goto('/register')
  await page.getByLabel('Full name').fill(user.name)
  await page.getByLabel('Email address').fill(user.email)
  await page.getByLabel('Password', { exact: true }).fill(user.password)
  await page.getByLabel('Account role').selectOption('seller')
  await page.getByRole('button', { name: 'Create account' }).click()
  await expect(page).toHaveURL(/\/login$/)
  await signIn(page, user)
  await expect(page.getByRole('heading', { name: 'Inventory' })).toBeVisible()
  await page.setViewportSize({ width: 1440, height: 1000 })
  await page.screenshot({
    path: info.outputPath('seller-dashboard.png'),
    fullPage: true,
  })
  const nav = page.getByRole('navigation', { name: 'Seller workspace' })
  await nav.getByRole('link', { name: 'My Products' }).click()
  await expect(page.getByText(/No products yet/)).toBeVisible()
  await nav.getByRole('link', { name: 'Add Product' }).click()
  await checkResponsive(page, 'Add Product')
  for (const [label, value] of [
    ['Product name', productBody.name],
    ['Category', productBody.category],
    ['Pack size', productBody.pack_size],
    ['Origin', productBody.origin],
    ['Price', productBody.price],
    ['Stock quantity', '6'],
    ['Description', productBody.description],
    ['Ingredients (optional)', productBody.ingredients],
  ]) {
    await page.getByLabel(label, { exact: true }).fill(value)
  }
  await page.screenshot({
    path: info.outputPath('add-product.png'),
    fullPage: true,
  })
  const created = page.waitForResponse(
    (response) =>
      response.url() === `${live}/seller/products` &&
      response.request().method() === 'POST',
  )
  await page.getByRole('button', { name: 'Create product' }).click()
  const response = await created
  expect(response.status()).toBe(201)
  expect(await response.headerValue('access-control-allow-origin')).toBe(origin)
  const { id, seller_id: sellerId } = await response.json()
  await expect(page.getByText('Product added.')).toBeVisible()
  expect(stored(id)).toMatchObject({
    ...productBody,
    id,
    seller_id: sellerId,
    is_active: true,
  })
  await checkResponsive(page, 'My Products')
  await expect(
    page.getByRole('button', { name: `Deactivate ${productBody.name}` }),
  ).toBeVisible()
  await page.screenshot({
    path: info.outputPath('my-products.png'),
    fullPage: true,
  })
  await page.setViewportSize({ width: 390, height: 844 })
  await page.screenshot({
    path: info.outputPath('my-products-mobile.png'),
    fullPage: true,
  })
  await page.getByRole('link', { name: `Edit ${productBody.name}` }).click()
  await checkResponsive(page, 'Edit Product')
  await expect(page.getByLabel('Product name')).toHaveValue(productBody.name)
  await expect(page.getByLabel('Stock quantity')).toHaveAttribute(
    'readonly',
    '',
  )
  await expect(page.getByLabel('Stock quantity')).toHaveValue('6')
  await page.getByLabel('Product name').fill('Edited dried pineapple')
  await page.getByLabel('Description').fill('Updated synthetic description')
  await page.getByLabel('Price', { exact: true }).fill('14.75')
  await page.getByLabel(/Ingredients/).fill('')
  await page.screenshot({
    path: info.outputPath('edit-product.png'),
    fullPage: true,
  })
  const patched = page.waitForResponse(
    (reply) =>
      reply.url() === `${live}/seller/products/${id}` &&
      reply.request().method() === 'PATCH',
  )
  await page.getByRole('button', { name: 'Save changes' }).click()
  const patch = await patched
  expect(patch.status()).toBe(200)
  expect(await patch.headerValue('access-control-allow-origin')).toBe(origin)
  const changes = {
    name: 'Edited dried pineapple',
    description: 'Updated synthetic description',
    price: '14.75',
    ingredients: null,
  }
  expect(patch.request().postDataJSON()).toEqual(changes)
  await expect(page.getByText('Product updated.')).toBeVisible()
  await page.reload()
  const card = page.getByRole('listitem').filter({ hasText: changes.name })
  await expect(card.getByText(/14.75/)).toBeVisible()
  expect(stored(id)).toMatchObject({ ...changes, stock_quantity: 6 })
  page.once('dialog', (dialog) => dialog.accept())
  await card.getByRole('button', { name: `Deactivate ${changes.name}` }).click()
  await expect(card.getByText('Inactive', { exact: true })).toBeVisible()
  expect(stored(id)).toMatchObject({
    is_active: false,
    stock_quantity: 6,
    price: '14.75',
  })
  await card.getByRole('button', { name: `Activate ${changes.name}` }).click()
  await expect(card.getByText('Active', { exact: true })).toBeVisible()
  expect(stored(id)).toMatchObject({
    is_active: true,
    stock_quantity: 6,
    price: '14.75',
  })
  await page.getByRole('button', { name: 'Log out' }).click()
  await expect(page).toHaveURL(/\/login$/)
  await signIn(page, user)
  await nav.getByRole('link', { name: 'My Products' }).click()
  await expect(card.getByText(/14.75/)).toBeVisible()
  expect(errors).toEqual([])
})

test('cross-seller and buyer controls reject access without changing PostgreSQL records', async ({
  page,
  request,
}) => {
  const a = await apiAccount(request, 'seller')
  const b = await apiAccount(request, 'seller')
  const buyer = await apiAccount(request, 'buyer')
  const product = await createProduct(request, b.headers)
  const before = stored(product.id)
  const path = `${live}/seller/products/${product.id}`
  expect(
    (
      await (
        await request.get(`${live}/seller/products`, { headers: a.headers })
      ).json()
    ).items,
  ).toEqual([])
  for (const [headers, denied] of [
    [a.headers, 404],
    [buyer.headers, 403],
    [{}, 401],
    [{ Authorization: 'Bearer invalid' }, 401],
  ]) {
    expect(
      (
        await request.patch(path, { headers, data: { name: 'Denied' } })
      ).status(),
    ).toBe(denied)
    expect(
      (
        await request.patch(`${path}/availability`, {
          headers,
          data: { is_active: false },
        })
      ).status(),
    ).toBe(denied)
    if (denied !== 404)
      expect(
        (await request.get(`${live}/seller/products`, { headers })).status(),
      ).toBe(denied)
  }
  const edit = `/seller/products/${product.id}/edit`
  await page.goto(edit)
  await expect(page).toHaveURL(/\/login$/)
  for (const [session, expectedPath] of [
    [buyer, /\/buyer\/dashboard$/],
    [a, /\/edit$/],
  ]) {
    await page.evaluate(
      (value) => sessionStorage.setItem('dryleaf.access_token', value),
      session.headers.Authorization.slice(7),
    )
    await page.goto(edit)
    await expect(page).toHaveURL(expectedPath)
    if (session === a) {
      await expect(page.getByRole('alert')).toContainText(
        'Product not found in your inventory',
      )
      await expect(page.getByLabel('Product name')).toHaveCount(0)
      await page.goto('/seller/products/invalid/edit')
      await expect(
        page.getByRole('heading', { name: /page isn.t in the pantry/i }),
      ).toBeVisible()
    }
  }
  expect(stored(product.id)).toEqual(before)
  const missing = await request.patch(
    `${live}/seller/products/${product.id + 1_000_000}`,
    { headers: a.headers, data: { name: 'Missing product' } },
  )
  expect(missing.status()).toBe(404)
})

test('validation, real network failure, duplicate pending edit and expired session are handled', async ({
  page,
  request,
}) => {
  const seller = await apiAccount(request, 'seller')
  const product = await createProduct(request, seller.headers)
  await page.goto('/login')
  await page.evaluate(
    (value) => sessionStorage.setItem('dryleaf.access_token', value),
    seller.headers.Authorization.slice(7),
  )
  await page.goto('/seller/products/new')
  for (const [label, value] of [
    ['Product name', 'Invalid draft'],
    ['Category', 'Fruit'],
    ['Pack size', '250 g'],
    ['Price', '1.005'],
    ['Stock quantity', '-1'],
    ['Description', 'Invalid draft'],
  ]) {
    await page.getByLabel(label, { exact: true }).fill(value)
  }
  await page.getByRole('button', { name: 'Create product' }).click()
  await expect(page.getByText('Origin is required.')).toBeVisible()
  await expect(page.getByText(/2 decimal places/)).toBeVisible()
  await expect(page.getByText(/whole number between/)).toBeVisible()
  await expect(page.getByText('Product added.')).toHaveCount(0)
  expect(
    (
      await request.post(`${live}/seller/products`, {
        headers: seller.headers,
        data: {
          ...productBody,
          origin: '',
          price: '1.005',
          stock_quantity: -1,
        },
      })
    ).status(),
  ).toBe(422)
  expect(
    (
      await (
        await request.get(`${live}/seller/products`, {
          headers: seller.headers,
        })
      ).json()
    ).total,
  ).toBe(1)

  await page.goto(`/seller/products/${product.id}/edit`)
  await page.getByLabel('Product name').fill('Saved once')
  const save = page.getByRole('button', { name: 'Save changes' })
  await page.context().setOffline(true)
  try {
    await save.click()
    await expect(page.getByRole('alert')).toContainText(
      'Unable to reach DryLeaf',
    )
    await expect(page.getByText('Product updated.')).toHaveCount(0)
    expect(stored(product.id).name).toBe(productBody.name)
  } finally {
    await page.context().setOffline(false)
  }

  // Hold a real row lock so the first PATCH stays pending without delaying or mocking HTTP.
  const patchRequests = []
  page.on('request', (entry) => {
    if (entry.method() === 'PATCH') patchRequests.push(entry.url())
  })
  const lock = spawn(python, probeArgs('hold', product.id), {
    stdio: ['pipe', 'pipe', 'ignore'],
  })
  const closed = once(lock, 'close')
  try {
    const ready = await Promise.race([once(lock.stdout, 'data'), closed])
    expect(String(ready[0]).trim()).toBe('locked')
    await save.click()
    await expect(page.getByRole('button', { name: 'Saving…' })).toBeDisabled()
    await page.locator('form').evaluate((form) => form.requestSubmit())
  } finally {
    lock.stdin.end()
    await closed
  }
  await expect(page.getByText('Product updated.')).toBeVisible()
  expect(stored(product.id).name).toBe('Saved once')
  expect(patchRequests).toEqual([`${live}/seller/products/${product.id}`])

  const header = Buffer.from(
    JSON.stringify({ alg: 'HS256', typ: 'JWT' }),
  ).toString('base64url')
  const payload = Buffer.from(
    JSON.stringify({
      sub: String(seller.user.id),
      exp: Math.floor(Date.now() / 1000) - 60,
    }),
  ).toString('base64url')
  const signature = createHmac('sha256', process.env.JWT_SECRET_KEY)
    .update(`${header}.${payload}`)
    .digest('base64url')
  const expired = `${header}.${payload}.${signature}`
  expect(
    (
      await request.get(`${live}/seller/products`, {
        headers: { Authorization: `Bearer ${expired}` },
      })
    ).status(),
  ).toBe(401)
  await page.evaluate(
    (token) => sessionStorage.setItem('dryleaf.access_token', token),
    expired,
  )
  await page.reload()
  await expect(page).toHaveURL(/\/login$/)
  expect(
    await page.evaluate(
      () => sessionStorage.getItem('dryleaf.access_token') === null,
    ),
  ).toBe(true)
})
