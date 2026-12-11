import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { App } from './App'
import { buyerDestination } from './navigation'

const account = (role) => ({
  id: 1,
  name: 'Kamal Perera',
  email: 'kamal@example.com',
  role,
})

describe('public onboarding', () => {
  it('opens the storefront without requesting protected data', () => {
    window.history.replaceState(null, '', '/')
    render(<App />)
    expect(
      screen.getByRole('link', { name: /Explore products/ }),
    ).toHaveAttribute('href', '/products')
    expect(calls).toHaveLength(0)
  })
  it.each(['buyer', 'seller'])(
    'preselects the %s registration entry',
    (role) => {
      window.history.replaceState(null, '', '/register?role=' + role)
      render(<App />)
      expect(screen.getByLabelText('Account role')).toHaveValue(role)
    },
  )
  it.each([
    'https://example.org/products',
    '//example.org',
    '/seller/orders',
    '/products/../seller',
    '/%2fexample.org',
    '/products\\example.org',
  ])('rejects destination %s', (value) => {
    expect(buyerDestination(value)).toBeNull()
  })
  it('keeps a catalogue filter and product detail destination', () => {
    expect(buyerDestination('/products?category=Spices')).toBe(
      '/products?category=Spices',
    )
    expect(buyerDestination('/products/42')).toBe('/products/42')
  })
  it.each([
    ['buyer', 'https://example.org/private', '/buyer/dashboard'],
    ['seller', '/products/42', '/seller/dashboard'],
  ])(
    'routes the authenticated %s using the server role',
    async (role, next, expected) => {
      window.history.replaceState(
        null,
        '',
        '/login?' + new URLSearchParams({ next }),
      )
      render(<App />)
      fireEvent.change(screen.getByLabelText('Email address'), {
        target: { value: role + '@example.com' },
      })
      fireEvent.change(screen.getByLabelText('Password'), {
        target: { value: 'TestPassword123!' },
      })
      fireEvent.click(screen.getByRole('button', { name: 'Log in' }))
      await waitFor(() => expect(window.location.pathname).toBe(expected))
    },
  )
  it.each(['guest', 'buyer', 'seller'])(
    'offers the %s a usable recovery link',
    async (role) => {
      if (role !== 'guest')
        sessionStorage.setItem('dryleaf.access_token', role + '-token')
      window.history.replaceState(null, '', '/unknown-page')
      render(<App />)
      const link = await screen.findByRole('link', { name: /Back to / })
      expect(link).toHaveAttribute(
        'href',
        role === 'guest' ? '/' : '/' + role + '/dashboard',
      )
    },
  )
})
let calls
let recentOrders
let failDashboard
beforeEach(() => {
  sessionStorage.clear()
  window.history.replaceState(null, '', '/login')
  calls = []
  recentOrders = { items: [], total: 0, page: 1, page_size: 3 }
  failDashboard = null
  vi.stubGlobal(
    'fetch',
    vi.fn(async (url, options) => {
      const path = new URL(url).pathname
      calls.push({ path, ...options })
      const details = options.body ? JSON.parse(options.body) : {}
      const role = options.headers.Authorization?.includes('seller')
        ? 'seller'
        : 'buyer'
      let status = 200
      let data
      if (path === '/auth/register') data = { user: account(details.role) }
      else if (path === '/auth/login')
        data = {
          access_token: details.email.startsWith('seller')
            ? 'seller-token'
            : 'buyer-token',
          token_type: 'bearer',
          user: account(
            details.email.startsWith('seller') ? 'seller' : 'buyer',
          ),
        }
      else if (path === '/auth/me') data = account(role)
      else if (failDashboard && path === '/buyer/orders') {
        status = failDashboard
        data = { detail: status === 403 ? 'Access denied.' : 'Invalid token' }
      } else if (path === '/buyer/cart')
        data = {
          items: [],
          total_items: 0,
          total_quantity: 0,
          total_price: '0.00',
        }
      else if (path === '/buyer/orders') data = recentOrders
      else if (path === '/products' || path === '/seller/orders')
        data = { items: [], total: 0, page: 1, page_size: 20 }
      else if (path === '/seller/dashboard')
        data = {
          inventory: [],
          summary: { total_products: 0, available_packs: 0 },
          user: account(role),
        }
      else
        data = { message: `Welcome to ${role} dashboard`, user: account(role) }
      return { ok: status < 400, status, json: async () => data }
    }),
  )
})
afterEach(() => vi.unstubAllGlobals())

it('displays the server order count independently of the recent page size', async () => {
  recentOrders = {
    items: [
      {
        id: 12,
        created_at: '2026-12-01T12:00:00Z',
        currency: 'USD',
        total_price: '15.00',
        status: 'PROCESSING',
        payment_status: 'NOT_PAID',
        product_names: ['Pepper'],
      },
    ],
    total: 17,
    page: 1,
    page_size: 3,
  }
  sessionStorage.setItem('dryleaf.access_token', 'buyer-token')
  window.history.replaceState(null, '', '/buyer/dashboard')
  render(<App />)
  expect(await screen.findByText('17 orders in total')).toBeVisible()
  expect(screen.getByRole('link', { name: 'Order #12' })).toHaveAttribute(
    'href',
    '/buyer/orders/12',
  )
  expect(screen.getByText('Processing')).toBeVisible()
})

describe('application authentication integration (mock HTTP)', () => {
  for (const role of ['buyer', 'seller']) {
    it(`logs in and restores the ${role} session, guards roles, then logs out`, async () => {
      const view = render(<App />)
      fireEvent.change(screen.getByLabelText('Email address'), {
        target: { value: `${role}@example.com` },
      })
      fireEvent.change(screen.getByLabelText('Password'), {
        target: { value: 'TestPassword123!' },
      })
      fireEvent.click(screen.getByRole('button', { name: 'Log in' }))
      if (role === 'seller')
        await screen.findByRole('heading', { name: 'Inventory' })
      else await screen.findByText('0 orders in total')
      expect(window.location.pathname).toBe(`/${role}/dashboard`)
      expect(
        calls.find(
          (call) =>
            call.path ===
            (role === 'buyer' ? '/buyer/orders' : '/seller/dashboard'),
        ).headers.Authorization,
      ).toBe(`Bearer ${role}-token`)
      view.unmount()
      window.history.replaceState(
        null,
        '',
        `/${role === 'buyer' ? 'seller' : 'buyer'}/dashboard`,
      )
      render(<App />)
      if (role === 'seller')
        await screen.findByRole('heading', { name: 'Inventory' })
      else await screen.findByText('0 orders in total')
      await waitFor(() =>
        expect(window.location.pathname).toBe(`/${role}/dashboard`),
      )
      expect(
        calls.some(
          (call) =>
            call.path === '/auth/me' &&
            call.headers.Authorization === `Bearer ${role}-token`,
        ),
      ).toBe(true)
      fireEvent.click(screen.getByRole('button', { name: 'Log out' }))
      await screen.findByRole('heading', { name: 'Welcome back' })
      expect(sessionStorage.getItem('dryleaf.access_token')).toBeNull()
    })
    it(`registers a ${role} and redirects to login`, async () => {
      window.history.replaceState(null, '', '/register')
      render(<App />)
      for (const [label, value] of [
        ['Full name', 'Kamal Perera'],
        ['Email address', 'kamal@example.com'],
        ['Password', 'TestPassword123!'],
        ['Account role', role],
      ]) {
        fireEvent.change(screen.getByLabelText(label), { target: { value } })
      }
      fireEvent.click(screen.getByRole('button', { name: 'Create account' }))
      await screen.findByRole('heading', { name: 'Welcome back' })
      expect(JSON.parse(calls[0].body)).toEqual({
        name: 'Kamal Perera',
        email: 'kamal@example.com',
        password: 'TestPassword123!',
        role,
      })
      expect(window.location.pathname).toBe('/login')
    })
  }
  it('redirects unauthenticated dashboard visits', async () => {
    window.history.replaceState(null, '', '/seller/dashboard')
    render(<App />)
    await screen.findByRole('heading', { name: 'Welcome back' })
    expect(window.location.pathname).toBe('/login')
  })
  for (const status of [401, 403])
    it(`handles dashboard ${status} correctly`, async () => {
      sessionStorage.setItem('dryleaf.access_token', 'buyer-token')
      failDashboard = status
      render(<App />)
      if (status === 401) {
        await screen.findByRole('heading', { name: 'Welcome back' })
        expect(sessionStorage.getItem('dryleaf.access_token')).toBeNull()
      } else {
        await screen.findByText('Access denied.')
        expect(sessionStorage.getItem('dryleaf.access_token')).toBe(
          'buyer-token',
        )
      }
    })
})
