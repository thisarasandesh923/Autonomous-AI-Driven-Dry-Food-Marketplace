import {
  act,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from '@testing-library/react'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { App } from '../../app/App'

const account = {
  id: 1,
  name: 'Seller Test',
  email: 'seller@example.com',
  role: 'seller',
}
const product = {
  id: 42,
  seller_id: 1,
  name: 'Dried mango',
  category: 'Fruit',
  origin: 'Sri Lanka',
  description: 'Unsweetened',
  pack_size: '250 g',
  price: '12.50',
  stock_quantity: 0,
  is_active: true,
  image_url: null,
  ingredients: 'Mango',
}
const response = (data, status = 200) => ({
  status,
  ok: status < 400,
  json: async () => data,
})
let products
let requests
let handleProducts
let user

beforeEach(() => {
  user = account
  products = [
    product,
    {
      ...product,
      id: 43,
      name: 'Dried banana',
      is_active: false,
      stock_quantity: 4,
    },
  ]
  requests = []
  handleProducts = ({ method }) =>
    method === 'GET'
      ? response({ items: products, total: products.length })
      : response(product, 201)
  sessionStorage.clear()
  sessionStorage.setItem('dryleaf.access_token', 'test-seller-token')
  vi.stubGlobal(
    'fetch',
    vi.fn(async (url, options) => {
      const path = new URL(url).pathname
      const entry = {
        ...options,
        path,
        body: options.body ? JSON.parse(options.body) : undefined,
      }
      requests.push(entry)
      if (path === '/auth/me') return response(user)
      if (path === '/buyer/cart')
        return response({
          items: [],
          total_items: 0,
          total_quantity: 0,
          total_price: '0.00',
        })
      if (path === '/buyer/orders' || path === '/products')
        return response({ items: [], total: 0, page: 1, page_size: 3 })
      return handleProducts(entry)
    }),
  )
})
afterEach(() => {
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
})

function open(path = '/seller/products') {
  window.history.replaceState(null, '', path)
  render(<App />)
}

function change(label, value) {
  fireEvent.change(screen.getByLabelText(label), { target: { value } })
}

function fillCreate() {
  change('Product name', 'Dried mango')
  change('Category', 'Fruit')
  change('Pack size', '250 g')
  change('Origin', 'Sri Lanka')
  change('Price', '12.50')
  change('Stock quantity', '0')
  change('Description', 'Unsweetened')
}

it('lists actual owned products, availability, stock, and count without labelling prices USD', async () => {
  open()
  await screen.findByRole('heading', { name: 'Dried mango' })
  expect(screen.getByText('2 products')).toBeVisible()
  expect(screen.getByText('Active', { exact: true })).toBeVisible()
  expect(screen.getByText('Inactive', { exact: true })).toBeVisible()
  expect(screen.getByText('Stock: 0 · Out of stock')).toBeVisible()
  expect(screen.getAllByText(/12.50 · currency not configured/)).toHaveLength(2)
  expect(
    screen.getByRole('link', { name: 'Edit Dried mango' }),
  ).toHaveAttribute('href', '/seller/products/42/edit')
})

it('shows loading followed by an empty inventory', async () => {
  let resolve
  handleProducts = () =>
    new Promise((done) => {
      resolve = done
    })
  open()
  await screen.findByText(/Loading pantry data/)
  await act(async () => resolve(response({ items: [], total: 0 })))
  expect(await screen.findByText(/No products yet/)).toBeVisible()
})

it('shows a list error and retries the live request', async () => {
  handleProducts = () => response({ detail: 'Inventory unavailable' }, 503)
  open()
  expect(await screen.findByRole('alert')).toHaveTextContent(
    'Inventory unavailable',
  )
  handleProducts = () => response({ items: [product], total: 1 })
  fireEvent.click(screen.getByRole('button', { name: 'Try again' }))
  expect(
    await screen.findByRole('heading', { name: 'Dried mango' }),
  ).toBeVisible()
})

it('validates origin, decimal price, stock and image URL before submitting', async () => {
  open('/seller/products/new')
  await screen.findByRole('heading', { name: 'Add Product' })
  fillCreate()
  change('Origin', ' ')
  change('Stock quantity', '-1')
  change('Price', '2.345')
  change(/Image URL/, 'ftp://example.com/image')
  fireEvent.click(screen.getByRole('button', { name: 'Create product' }))
  expect(screen.getByText('Origin is required.')).toBeVisible()
  expect(screen.getByText(/whole number between/)).toBeVisible()
  expect(screen.getByText(/2 decimal places/)).toBeVisible()
  expect(screen.getByText(/valid HTTP or HTTPS/)).toBeVisible()
  expect(requests.some(({ method }) => method === 'POST')).toBe(false)
})

it('preserves input and API field errors, guards duplicate submission, and navigates after confirmed creation', async () => {
  let resolvePost
  handleProducts = ({ method }) =>
    method === 'POST'
      ? new Promise((done) => {
          resolvePost = done
        })
      : response({ items: [product], total: 1 })
  open('/seller/products/new')
  await screen.findByRole('heading', { name: 'Add Product' })
  fillCreate()
  const submit = screen.getByRole('button', { name: 'Create product' })
  fireEvent.click(submit)
  fireEvent.submit(submit.closest('form'))
  await waitFor(() =>
    expect(requests.filter(({ method }) => method === 'POST')).toHaveLength(1),
  )
  expect(requests.find(({ method }) => method === 'POST')).toMatchObject({
    headers: { Authorization: 'Bearer test-seller-token' },
    body: {
      name: 'Dried mango',
      price: '12.50',
      stock_quantity: 0,
      origin: 'Sri Lanka',
    },
  })
  expect(screen.queryByText('Product added.')).not.toBeInTheDocument()
  await act(async () =>
    resolvePost(
      response(
        { detail: [{ loc: ['body', 'name'], msg: 'Name already used' }] },
        422,
      ),
    ),
  )
  expect(await screen.findByText('Name already used')).toBeVisible()
  expect(screen.getByLabelText('Price')).toHaveValue('12.50')
  fireEvent.click(screen.getByRole('button', { name: 'Create product' }))
  await act(async () => resolvePost(response(product, 201)))
  expect(await screen.findByText('Product added.')).toBeVisible()
  expect(window.location.pathname).toBe('/seller/products')
})

it('loads an edit URL directly and submits only permitted changed fields, including nullable clearing', async () => {
  handleProducts = ({ method }) =>
    method === 'PATCH'
      ? response({ ...product, price: '13.90', ingredients: null })
      : response({ items: [product], total: 1 })
  open('/seller/products/42/edit')
  expect(await screen.findByLabelText('Product name')).toHaveValue(
    'Dried mango',
  )
  expect(screen.getByLabelText('Stock quantity')).toHaveAttribute('readonly')
  change('Price', '13.90')
  change(/Ingredients/, '')
  fireEvent.click(screen.getByRole('button', { name: 'Save changes' }))
  expect(await screen.findByText('Product updated.')).toBeVisible()
  expect(requests.find(({ method }) => method === 'PATCH')).toMatchObject({
    path: '/seller/products/42',
    body: { price: '13.90', ingredients: null },
  })
  expect(requests.find(({ method }) => method === 'PATCH').body).toEqual({
    price: '13.90',
    ingredients: null,
  })
})

it('handles a missing product without rendering an edit form', async () => {
  open('/seller/products/999/edit')
  expect(await screen.findByRole('alert')).toHaveTextContent(
    'Product not found in your inventory.',
  )
  expect(screen.queryByLabelText('Product name')).not.toBeInTheDocument()
})

it('changes availability only on confirmed responses and preserves the previous state on error', async () => {
  vi.spyOn(window, 'confirm').mockReturnValue(true)
  let resolvePatch
  handleProducts = ({ method }) =>
    method === 'PATCH'
      ? new Promise((done) => {
          resolvePatch = done
        })
      : response({ items: [product], total: 1 })
  open()
  const card = (
    await screen.findByRole('heading', { name: 'Dried mango' })
  ).closest('li')
  fireEvent.click(
    within(card).getByRole('button', { name: 'Deactivate Dried mango' }),
  )
  expect(
    within(card).getByRole('button', { name: 'Updating Dried mango' }),
  ).toBeDisabled()
  expect(within(card).getByText('Active', { exact: true })).toBeVisible()
  await act(async () =>
    resolvePatch(response({ detail: 'Could not change availability' }, 503)),
  )
  expect(await within(card).findByRole('alert')).toHaveTextContent(
    'Could not change availability',
  )
  fireEvent.click(
    within(card).getByRole('button', { name: 'Deactivate Dried mango' }),
  )
  await act(async () =>
    resolvePatch(response({ ...product, is_active: false })),
  )
  expect(
    await within(card).findByRole('button', { name: 'Activate Dried mango' }),
  ).toBeEnabled()
  expect(within(card).getByText('Inactive', { exact: true })).toBeVisible()
})

it.each(['signed out', 'buyer'])(
  'guards seller management routes when %s',
  async (role) => {
    if (role === 'signed out') sessionStorage.clear()
    else user = { ...account, role: 'buyer' }
    open('/seller/products/42/edit')
    await waitFor(() =>
      expect(window.location.pathname).toBe(
        role === 'signed out' ? '/login' : '/buyer/dashboard',
      ),
    )
    expect(requests.some(({ path }) => path === '/seller/products')).toBe(false)
  },
)
