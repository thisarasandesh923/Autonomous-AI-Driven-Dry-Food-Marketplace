import { act, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { App } from '../../app/App'

const product = {
  id: 7,
  name: 'Cinnamon',
  seller: { name: 'Example seller' },
  origin: 'Sri Lanka',
  category: 'Spices',
  description: 'Dried cinnamon',
  price: '12.50',
  pack_size: '100 g',
  stock_quantity: 5,
  is_active: true,
}
let calls
let quantity
let orderResult
let listing
let overrides

function cartResponse(count, listing = product) {
  const total = (count * 12.5).toFixed(2)
  return Response.json({
    items: count
      ? [
          {
            id: 9,
            product_id: listing.id,
            product: listing,
            quantity: count,
            unit_price: '12.50',
            subtotal: total,
          },
        ]
      : [],
    total_quantity: count,
    total_price: total,
  })
}

function respond(method, path, handler) {
  overrides.set(`${method} ${path}`, handler)
}

function deferred() {
  let resolve
  const promise = new Promise((complete) => {
    resolve = complete
  })
  return { promise, resolve }
}

function orderCalls() {
  return calls.filter(({ path }) => path === '/buyer/orders')
}

const validDelivery = {
  'Recipient name': 'Example Buyer',
  Phone: '+94 (77) 123-4567',
  'Address line 1': 'Example address',
  City: 'Matara',
  'Postal code': '81000',
  Country: 'Sri Lanka',
}

function fillDelivery(fields = validDelivery) {
  for (const [label, value] of Object.entries(fields))
    fireEvent.change(screen.getByLabelText(label, { exact: true }), {
      target: { value },
    })
}

beforeEach(() => {
  quantity = 0
  listing = { ...product }
  overrides = new Map()
  calls = []
  orderResult = () =>
    Response.json({ detail: 'Stock changed' }, { status: 409 })
  sessionStorage.setItem('dryleaf.access_token', 'buyer-test')
  vi.stubGlobal(
    'fetch',
    vi.fn(async (url, options) => {
      const path = new URL(url).pathname
      const body = options.body && JSON.parse(options.body)
      const method = options.method
      calls.push({ path, method, body, headers: options.headers })
      const override = overrides.get(`${method} ${path}`)
      if (override) return override(options)
      if (path === '/auth/me') return Response.json({ id: 1, role: 'buyer' })
      if (path === '/products/7') return Response.json(listing)
      if (path === '/buyer/cart') return cartResponse(quantity, listing)
      if (path === '/buyer/cart/items' && method === 'POST') {
        quantity += body.quantity
        return Response.json({ id: 9, quantity }, { status: 201 })
      }
      if (path === '/buyer/cart/items/9' && method === 'PATCH') {
        quantity = body.quantity
        return Response.json({ id: 9, quantity })
      }
      if (path === '/buyer/cart/items/9' && method === 'DELETE') {
        quantity = 0
        return new Response(null, { status: 204 })
      }
      if (path === '/buyer/orders') return orderResult()
      return Response.json({ detail: 'Unexpected request' }, { status: 404 })
    }),
  )
})

afterEach(() => {
  sessionStorage.clear()
  vi.unstubAllGlobals()
})

function open(path) {
  window.history.replaceState(null, '', path)
  return render(<App />)
}

it('adds a canonical product and refreshes quantity, totals, updates and removal', async () => {
  open('/products/7')
  fireEvent.click(
    await screen.findByRole('button', { name: 'Increase quantity' }),
  )
  fireEvent.click(screen.getByRole('button', { name: 'Add to cart' }))
  expect(await screen.findByText('Added to your cart.')).toBeVisible()
  expect(calls.find(({ method }) => method === 'POST')).toMatchObject({
    path: '/buyer/cart/items',
    body: { product_id: 7, quantity: 2 },
    headers: { Authorization: 'Bearer buyer-test' },
  })
  fireEvent.click(screen.getByRole('link', { name: 'View cart' }))
  expect(await screen.findByText('Total (2 packs) · 25.00')).toBeVisible()
  fireEvent.change(screen.getByRole('spinbutton', { name: 'Quantity' }), {
    target: { value: '3' },
  })
  fireEvent.click(screen.getByRole('button', { name: 'Update' }))
  expect(await screen.findByText('Total (3 packs) · 37.50')).toBeVisible()
  fireEvent.click(screen.getByRole('button', { name: 'Remove' }))
  expect(await screen.findByText(/Your cart is empty/)).toBeVisible()
  expect(screen.queryByRole('link', { name: 'Proceed to checkout' })).toBeNull()
})

it('validates delivery and retries checkout with the same key after a lost response', async () => {
  quantity = 2
  open('/buyer/checkout')
  expect(await screen.findByText(/Test payment is simulated/)).toBeVisible()
  const confirm = screen.getByRole('button', { name: 'Confirm order' })
  const delivery = {
    recipient_name: 'Example Buyer',
    phone: '+94 (77) 123-4567',
    address_line_1: 'Example address',
    address_line_2: null,
    city: 'Matara',
    postal_code: '81000',
    country: 'Sri Lanka',
  }
  for (const [label, value] of [
    ['Recipient name', ' Example Buyer '],
    ['Phone', 'bad phone'],
    ['Address line 1', delivery.address_line_1],
    ['City', delivery.city],
    ['Postal code', delivery.postal_code],
    ['Country', delivery.country],
  ]) {
    fireEvent.change(screen.getByLabelText(label, { exact: true }), {
      target: { value },
    })
  }
  fireEvent.click(confirm)
  expect(screen.getByText(/Enter a phone number/)).toBeVisible()
  expect(calls.some(({ path }) => path === '/buyer/orders')).toBe(false)
  fireEvent.change(screen.getByLabelText('Phone'), {
    target: { value: delivery.phone },
  })
  fireEvent.click(confirm)
  expect(await screen.findByText('Stock changed')).toBeVisible()
  expect(screen.getByText('Total (2 packs) · 25.00')).toBeVisible()
  orderResult = async () => {
    throw new TypeError('Network failure')
  }
  fireEvent.click(confirm)
  expect(await screen.findByText(/Unable to reach DryLeaf/)).toBeVisible()
  expect(screen.getByText('Total (2 packs) · 25.00')).toBeVisible()

  let completeOrder
  orderResult = () =>
    new Promise((resolve) => {
      completeOrder = resolve
    })
  const recover = screen.getByRole('button', { name: 'Recover order' })
  fireEvent.click(recover)
  expect(recover).toBeDisabled()
  fireEvent.click(recover)
  await waitFor(() => expect(orderCalls()).toHaveLength(3))
  const orders = orderCalls()
  expect(orders[0].headers['Idempotency-Key']).toMatch(/^[0-9a-f-]{36}$/)
  expect(orders[1]).toEqual(orders[0])
  expect(orders[2]).toEqual({
    ...orders[0],
    headers: { ...orders[0].headers, 'Idempotency-Replay-Only': 'true' },
  })
  expect(orders[1].body).toEqual({ delivery, payment_method: 'TEST_PAYMENT' })
  quantity = 0
  completeOrder(
    Response.json(
      { id: 101, payment_status: 'NOT_PAID', total_price: '25.00' },
      { status: 201 },
    ),
  )
  expect(
    await screen.findByRole('heading', { name: 'Order #101 created' }),
  ).toBeVisible()
  expect(screen.getByText(/NOT_PAID/)).toBeVisible()
  expect(window.location.pathname).toBe('/buyer/checkout/confirmation/101')
  await waitFor(() =>
    expect(
      screen.getByRole('link', { name: 'Shopping cart, 0 packs' }),
    ).toBeVisible(),
  )
})

it('keeps the unresolved attempt across reload, a changed cart and expired authentication', async () => {
  quantity = 2
  orderResult = () => {
    throw new TypeError('Response lost')
  }
  const first = open('/buyer/checkout')
  const confirm = await screen.findByRole('button', { name: 'Confirm order' })
  fillDelivery()
  fireEvent.click(confirm)
  await screen.findByText(/Unable to reach DryLeaf/)
  const original = orderCalls()[0]
  first.unmount()

  quantity = 3
  listing = { ...product, id: 8, name: 'New cart item' }
  orderResult = () =>
    Response.json({ detail: 'Expired session' }, { status: 401 })
  const expired = open('/buyer/checkout')
  const recover = await screen.findByRole('button', { name: 'Recover order' })
  expect(await screen.findByText('New cart item')).toBeVisible()
  expect(screen.queryByRole('button', { name: 'Confirm order' })).toBeNull()
  fillDelivery({ ...validDelivery, City: 'Different city' })
  fireEvent.click(recover)
  await screen.findByText(/Enter the same delivery information/)
  expect(orderCalls()).toHaveLength(1)
  fillDelivery()
  fireEvent.click(recover)
  await screen.findByRole('heading', { name: 'Welcome back' })
  expect(orderCalls()[1].headers['Idempotency-Key']).toBe(
    original.headers['Idempotency-Key'],
  )
  expired.unmount()

  sessionStorage.setItem('dryleaf.access_token', 'other-buyer-test')
  respond('GET', '/auth/me', () => Response.json({ id: 2, role: 'buyer' }))
  const otherBuyer = open('/buyer/checkout')
  await screen.findByRole('button', { name: 'Confirm order' })
  expect(screen.queryByRole('button', { name: 'Recover order' })).toBeNull()
  otherBuyer.unmount()

  sessionStorage.setItem('dryleaf.access_token', 'buyer-test')
  respond('GET', '/auth/me', () => Response.json({ id: 1, role: 'buyer' }))
  orderResult = () =>
    Response.json({ id: 101, payment_status: 'NOT_PAID', total_price: '25.00' })
  open('/buyer/checkout')
  const retry = await screen.findByRole('button', { name: 'Recover order' })
  fillDelivery()
  fireEvent.click(retry)
  await screen.findByRole('heading', { name: 'Order #101 created' })
  expect(orderCalls()[2]).toEqual({
    ...original,
    headers: { ...original.headers, 'Idempotency-Replay-Only': 'true' },
  })
  expect(
    await screen.findByRole('link', { name: 'Shopping cart, 3 packs' }),
  ).toBeVisible()
})

it('only creates a new order on explicit confirmation after replay finds no order', async () => {
  quantity = 2
  orderResult = () => {
    throw new TypeError('Request lost')
  }
  open('/buyer/checkout')
  const confirm = await screen.findByRole('button', { name: 'Confirm order' })
  fillDelivery()
  fireEvent.click(confirm)
  await screen.findByText(/Unable to reach DryLeaf/)
  const recover = await screen.findByRole('button', { name: 'Recover order' })
  orderResult = () =>
    Response.json(
      { detail: 'No order was placed for this checkout' },
      { status: 404 },
    )
  fireEvent.click(recover)
  await screen.findByText('No order was placed for this checkout')
  const newConfirm = await screen.findByRole('button', {
    name: 'Confirm order',
  })
  expect(orderCalls()).toHaveLength(2)
  expect(orderCalls()[1].headers['Idempotency-Replay-Only']).toBe('true')
  expect(await screen.findByText('Total (2 packs) · 25.00')).toBeVisible()
  fillDelivery()
  orderResult = () =>
    Response.json(
      { id: 102, payment_status: 'NOT_PAID', total_price: '25.00' },
      { status: 201 },
    )
  fireEvent.click(newConfirm)
  await screen.findByRole('heading', { name: 'Order #102 created' })
  expect(orderCalls()[2].headers['Idempotency-Key']).not.toBe(
    orderCalls()[0].headers['Idempotency-Key'],
  )
  expect(orderCalls()[2].headers['Idempotency-Replay-Only']).toBeUndefined()
})

it('redirects unauthenticated checkout and does not request cart data', async () => {
  sessionStorage.clear()
  open('/buyer/checkout')
  expect(
    await screen.findByRole('heading', { name: 'Welcome back' }),
  ).toBeVisible()
  expect(calls).toEqual([])
})

it('shows loading, reports a failed cart read, and retries after a network failure', async () => {
  const first = deferred()
  respond('GET', '/buyer/cart', async () => {
    await first.promise
    return Response.json(
      { detail: 'Cart temporarily unavailable' },
      { status: 503 },
    )
  })
  open('/buyer/cart')
  await screen.findByRole('heading', { name: 'Shopping cart' })
  await waitFor(() =>
    expect(calls.some(({ path }) => path === '/buyer/cart')).toBe(true),
  )
  expect(screen.getByRole('status')).toHaveTextContent('Loading pantry data')
  expect(screen.queryByText(/Your cart is empty/)).toBeNull()
  first.resolve()
  expect(await screen.findByRole('alert')).toHaveTextContent(
    'Cart temporarily unavailable',
  )

  respond('GET', '/buyer/cart', () => {
    throw new TypeError('Network offline')
  })
  fireEvent.click(screen.getByRole('button', { name: 'Try again' }))
  expect(await screen.findByText(/Unable to reach DryLeaf/)).toBeVisible()

  respond('GET', '/buyer/cart', () => cartResponse(2))
  fireEvent.click(screen.getByRole('button', { name: 'Try again' }))
  expect(await screen.findByText(/Total \(2 packs\)/)).toBeVisible()
})

it.each([
  ['PATCH', 'Update', 'Only two packs are available'],
  ['DELETE', 'Remove', 'Cart item could not be removed'],
])(
  'preserves the cart after a rejected %s mutation',
  async (method, button, message) => {
    quantity = 2
    respond(method, '/buyer/cart/items/9', () =>
      Response.json({ detail: message }, { status: 409 }),
    )
    open('/buyer/cart')
    const action = await screen.findByRole('button', { name: button })
    if (method === 'PATCH')
      fireEvent.change(screen.getByRole('spinbutton', { name: 'Quantity' }), {
        target: { value: '3' },
      })
    fireEvent.click(action)
    expect(await screen.findByRole('alert')).toHaveTextContent(message)
    expect(screen.getByText(/Total \(2 packs\)/)).toBeVisible()
    expect(screen.getByRole('button', { name: button })).toBeEnabled()
  },
)

it('prevents repeat adds while pending and displays the backend stock conflict', async () => {
  const addition = deferred()
  respond('POST', '/buyer/cart/items', () => addition.promise)
  open('/products/7')
  const add = await screen.findByRole('button', { name: 'Add to cart' })
  fireEvent.click(add)
  expect(add).toBeDisabled()
  fireEvent.click(add)
  expect(calls.filter(({ method }) => method === 'POST')).toHaveLength(1)
  addition.resolve(
    Response.json(
      { detail: 'Requested quantity exceeds available stock' },
      { status: 409 },
    ),
  )
  expect(await screen.findByRole('alert')).toHaveTextContent(
    'Requested quantity exceeds available stock',
  )
  expect(add).toBeEnabled()
  expect(screen.queryByText('Added to your cart.')).toBeNull()
})

it.each([
  ['inactive', { is_active: false }],
  ['out of stock', { stock_quantity: 0 }],
])('disables Add to Cart for an %s product', async (_state, availability) => {
  listing = { ...product, ...availability }
  open('/products/7')
  const add = await screen.findByRole('button', { name: 'Add to cart' })
  expect(add).toBeDisabled()
  fireEvent.click(add)
  expect(calls.some(({ method }) => method === 'POST')).toBe(false)
})

it('discards Buyer A cart results that arrive after Buyer B signs in', async () => {
  const oldCart = deferred()
  const buyerB = {
    id: 2,
    role: 'buyer',
    name: 'Buyer B',
    email: 'buyer-b@example.com',
  }
  let oldSignal
  respond('GET', '/buyer/cart', ({ headers, signal }) => {
    if (headers.Authorization === 'Bearer buyer-test') {
      oldSignal = signal
      return oldCart.promise.then(() =>
        cartResponse(4, { ...product, name: 'Buyer A private item' }),
      )
    }
    return cartResponse(1, { ...product, name: 'Buyer B item' })
  })
  respond('POST', '/auth/login', () =>
    Response.json({
      user: buyerB,
      access_token: 'buyer-b-token',
      token_type: 'bearer',
    }),
  )
  respond('GET', '/auth/me', ({ headers }) =>
    Response.json(
      headers.Authorization === 'Bearer buyer-b-token'
        ? buyerB
        : { id: 1, role: 'buyer' },
    ),
  )
  respond('GET', '/buyer/dashboard', () =>
    Response.json({ message: 'Welcome Buyer B' }),
  )
  open('/buyer/cart')
  await waitFor(() => expect(oldSignal).toBeDefined())
  fireEvent.click(screen.getByRole('button', { name: 'Log out' }))
  expect(oldSignal.aborted).toBe(true)
  await screen.findByRole('heading', { name: 'Welcome back' })
  fireEvent.change(screen.getByLabelText('Email address'), {
    target: { value: buyerB.email },
  })
  fireEvent.change(screen.getByLabelText('Password'), {
    target: { value: 'TestPassword123!' },
  })
  fireEvent.click(screen.getByRole('button', { name: 'Log in' }))
  fireEvent.click(await screen.findByRole('link', { name: 'Shopping cart' }))
  expect(
    await screen.findByRole('link', { name: 'Buyer B item' }),
  ).toBeVisible()

  await act(async () => {
    oldCart.resolve(
      cartResponse(4, { ...product, name: 'Buyer A private item' }),
    )
    await oldCart.promise
  })
  expect(screen.queryByText('Buyer A private item')).toBeNull()
  expect(screen.getByText(/Total \(1 packs\)/)).toBeVisible()
  expect(screen.queryByText(/Total \(4 packs\)/)).toBeNull()
})

it.each([
  [{ is_active: false }, /product is no longer available/],
  [{ stock_quantity: 1 }, /Only 1 packs are available/],
])(
  'refreshes seller availability and stock when the buyer returns to the cart',
  async (change, message) => {
    quantity = 2
    open('/buyer/cart')
    fireEvent.click(
      await screen.findByRole('link', { name: 'Proceed to checkout' }),
    )
    await screen.findByRole('button', { name: 'Confirm order' })
    listing = { ...product, ...change }
    fireEvent.click(screen.getByRole('link', { name: 'Back to cart' }))
    expect(await screen.findByText(message)).toBeVisible()
    expect(
      screen.queryByRole('link', { name: 'Proceed to checkout' }),
    ).toBeNull()
  },
)

it.each([
  ['empty', 0, product, /Your cart is empty/],
  [
    'unavailable',
    2,
    { ...product, is_active: false },
    /Update or remove unavailable items/,
  ],
])(
  'blocks checkout for an %s cart',
  async (_state, count, cartProduct, message) => {
    quantity = count
    listing = cartProduct
    open('/buyer/checkout')
    expect(await screen.findByText(message)).toBeVisible()
    expect(screen.queryByRole('button', { name: 'Confirm order' })).toBeNull()
    expect(orderCalls()).toHaveLength(0)
  },
)

it.each([
  ['Recipient name', 150],
  ['Phone', 30],
  ['Address line 1', 255],
  ['Address line 2 (optional)', 255],
  ['City', 100],
  ['Postal code', 30],
  ['Country', 100],
])('enforces delivery field rules for %s', async (label, limit) => {
  quantity = 2
  open('/buyer/checkout')
  const confirm = await screen.findByRole('button', { name: 'Confirm order' })
  const field = screen.getByLabelText(label, { exact: true })
  expect(field).toHaveAttribute('maxlength', String(limit))
  fillDelivery()
  if (label !== 'Address line 2 (optional)') {
    expect(field).toBeRequired()
    fireEvent.change(field, { target: { value: '   ' } })
    fireEvent.click(confirm)
    expect(field).toHaveAttribute('aria-invalid', 'true')
  } else {
    expect(field).not.toBeRequired()
  }
  fireEvent.change(field, { target: { value: '1'.repeat(limit + 1) } })
  fireEvent.click(confirm)
  expect(field).toHaveAttribute('aria-invalid', 'true')
  expect(orderCalls()).toHaveLength(0)
})

it('shows backend validation beside the field and creates a new key only for a changed request', async () => {
  quantity = 2
  orderResult = () =>
    Response.json(
      {
        detail: [
          {
            loc: ['body', 'delivery', 'postal_code'],
            msg: 'Postal code is invalid',
          },
        ],
      },
      { status: 422 },
    )
  open('/buyer/checkout')
  const confirm = await screen.findByRole('button', { name: 'Confirm order' })
  fillDelivery()
  fireEvent.click(confirm)
  expect(await screen.findByText('Postal code is invalid')).toBeVisible()
  const postalCode = screen.getByLabelText('Postal code', { exact: true })
  expect(postalCode).toHaveAccessibleDescription('Postal code is invalid')
  expect(postalCode).toHaveAttribute('aria-invalid', 'true')

  orderResult = () =>
    Response.json({ detail: 'Stock changed' }, { status: 409 })
  fireEvent.change(postalCode, { target: { value: ' 81000 ' } })
  fireEvent.click(confirm)
  expect(await screen.findByText('Stock changed')).toBeVisible()
  expect(orderCalls()[1]).toEqual(orderCalls()[0])

  orderResult = () =>
    Response.json({ detail: 'Product unavailable' }, { status: 409 })
  fireEvent.change(postalCode, { target: { value: '82000' } })
  fireEvent.click(confirm)
  expect(await screen.findByText('Product unavailable')).toBeVisible()
  expect(orderCalls()[2].headers['Idempotency-Key']).not.toBe(
    orderCalls()[0].headers['Idempotency-Key'],
  )
  expect(orderCalls()[2].body.delivery.postal_code).toBe('82000')
  expect(screen.getByText(/Total \(2 packs\)/)).toBeVisible()
})

it('preserves gallery images and normalizes a live related product image URL', async () => {
  listing = {
    ...product,
    images: [
      { url: 'https://example.com/front.png', alt: 'Front of the pack' },
      { url: 'https://example.com/back.png', alt: 'Back of the pack' },
    ],
    image_url: 'https://example.com/unused.png',
    related: [
      {
        ...product,
        id: 8,
        name: 'Related cinnamon',
        image_url: 'https://example.com/related.png',
      },
    ],
  }
  open('/products/7')
  const gallery = await screen.findByRole('button', {
    name: 'View product image 2',
  })
  fireEvent.click(gallery)
  expect(gallery).toHaveAttribute('aria-pressed', 'true')
  expect(document.querySelector('.detail-gallery > img')).toHaveAttribute(
    'src',
    'https://example.com/back.png',
  )
  expect(screen.getByRole('img', { name: 'Related cinnamon' })).toHaveAttribute(
    'src',
    'https://example.com/related.png',
  )
  expect(
    screen.getByRole('heading', { name: 'Related cinnamon' }),
  ).toBeVisible()
})

it('uses the live image URL when gallery images are empty and omits absent related products', async () => {
  listing = {
    ...product,
    images: [],
    image_url: 'https://example.com/pack.png',
    related: null,
  }
  open('/products/7')
  await screen.findByRole('heading', { name: 'Cinnamon' })
  expect(document.querySelector('.detail-gallery > img')).toHaveAttribute(
    'src',
    'https://example.com/pack.png',
  )
  expect(
    screen.queryByRole('heading', { name: 'A few more for your pantry.' }),
  ).toBeNull()
})
