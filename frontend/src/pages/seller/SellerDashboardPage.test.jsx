import { fireEvent, render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { AuthContext } from '../../features/auth/AuthContext'
import { SellerDashboardPage } from './SellerDashboardPage'

const user = {
  id: 1,
  name: 'Seller One',
  email: 'one@example.com',
  role: 'seller',
}
const dashboard = {
  user,
  profile: null,
  is_demo: false,
  summary: {
    total_products: 1,
    available_packs: 5,
    approved_products: null,
    low_stock: null,
    revenue_minor: null,
    open_suborders: null,
    forecast_error: null,
  },
  inventory: [
    {
      id: 1,
      seller_id: 1,
      is_active: true,
      name: 'Own mango',
      price: '12.50',
      pack_size: '250 g',
      stock_quantity: 5,
    },
  ],
  orders: null,
  forecast: null,
  unavailable: { low_stock: 'Restock thresholds are not configured.' },
}

function orderPage(path, rows = []) {
  const pending = path.includes('PENDING')
  const size = pending ? 1 : 3
  const matches = pending
    ? rows.filter((row) => row.status === 'PENDING')
    : rows
  return {
    items: matches.slice(0, size),
    total: matches.length,
    page: 1,
    page_size: size,
  }
}

function mount(get, orders = async (path) => orderPage(path)) {
  return render(
    <AuthContext.Provider
      value={{
        user,
        get: (path, opts) =>
          path.startsWith('/seller/orders')
            ? orders(path, opts)
            : get(path, opts),
        logout: vi.fn(),
      }}
    >
      <SellerDashboardPage />
    </AuthContext.Provider>,
  )
}

describe('seller dashboard API rendering', () => {
  it('renders the real product contract without invented approvals, variants or currency', async () => {
    const get = vi.fn().mockResolvedValue(dashboard)
    const rows = Array.from({ length: 9 }, (_, index) => ({
      id: 9 - index,
      order_id: 9 - index,
      seller_id: user.id,
      status: index < 7 ? 'PENDING' : 'DELIVERED',
      subtotal: '12.50',
      currency: 'USD',
      created_at: '2026-01-01T10:00:00Z',
      updated_at: '2026-01-01T12:00:00Z',
      cancelled_at: null,
      items: [
        {
          id: 9 - index,
          product_id: 1,
          product_name: 'Mango at checkout',
          pack_size: '250 g',
          unit_price: '12.50',
          quantity: 1,
          subtotal: '12.50',
        },
      ],
    }))
    mount(get, async (path) => orderPage(path, rows))
    await screen.findByText('Own mango')
    expect(get).toHaveBeenCalledWith('/seller/dashboard', {
      signal: expect.any(AbortSignal),
    })
    expect(
      screen.getByText('Active listings').nextElementSibling,
    ).toHaveTextContent('1')
    expect(screen.getByText(/pending fulfillments/)).toHaveTextContent('7')
    expect(screen.getByText('250 g · 5 packs')).toBeVisible()
    expect(
      screen.getByText('Price 12.50 · currency not configured'),
    ).toBeVisible()
    expect(
      screen.queryByText(
        /Approved|Forecast error|Own revenue|Low stock|DEMO DATA/,
      ),
    ).toBeNull()
    expect(screen.getByText('Active', { exact: true })).toBeVisible()
  })

  it('distinguishes an empty account from an unavailable inventory', async () => {
    mount(
      vi.fn().mockResolvedValue({
        ...dashboard,
        inventory: [],
        summary: {
          ...dashboard.summary,
          total_products: 0,
          available_packs: 0,
        },
      }),
    )
    await screen.findByText('No products yet')
    expect(
      screen.getByRole('heading', { name: 'No products yet' }),
    ).toBeVisible()
  })

  it('keeps inventory available while recent fulfillments fail, then retries only the failed request', async () => {
    const get = vi.fn().mockResolvedValue(dashboard)
    let failed = true
    const orders = vi.fn(async (path) => {
      if (!path.includes('PENDING') && failed)
        throw new Error('Fulfillments temporarily unavailable.')
      return orderPage(path)
    })
    mount(get, orders)
    expect(
      await screen.findByText('Fulfillments temporarily unavailable.'),
    ).toBeVisible()
    expect(screen.getByText('Own mango')).toBeVisible()
    expect(screen.queryByText('Getting started')).toBeNull()
    failed = false
    fireEvent.click(screen.getByRole('button', { name: 'Try again' }))
    expect(await screen.findByText(/No fulfillments yet/)).toBeVisible()
    expect(get).toHaveBeenCalledTimes(1)
    expect(
      orders.mock.calls.filter(([path]) => path.includes('PENDING')),
    ).toHaveLength(1)
  })
  it('shows loading, then a request error, and retries without demo fallback', async () => {
    const get = vi
      .fn()
      .mockRejectedValueOnce(new Error('Dashboard temporarily unavailable'))
      .mockResolvedValue(dashboard)
    mount(get)
    expect(screen.getAllByText('Loading pantry data…')[0]).toBeVisible()
    await screen.findByRole('alert')
    expect(screen.queryByText('No products yet')).not.toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Try again' }))
    await screen.findByText('Own mango')
    expect(get).toHaveBeenCalledTimes(2)
  })
})
