import { act, fireEvent, render, screen, within } from '@testing-library/react'
import { expect, it, vi } from 'vitest'
import { AuthContext } from '../../features/auth/AuthContext'
import { CataloguePage } from './CataloguePage'

it('loads a canonical page through the session and replaces a broken product photo', async () => {
  const { promise, resolve } = Promise.withResolvers()
  const get = vi.fn(() => promise)
  window.history.replaceState({}, '', '/products?category=Fruit')
  render(
    <AuthContext.Provider value={{ get, user: { id: 1, role: 'buyer' } }}>
      <CataloguePage />
    </AuthContext.Provider>,
  )
  expect(screen.getByText('Loading pantry data…')).toBeVisible()
  expect(get).toHaveBeenCalledWith('/products?category=Fruit', {
    signal: expect.any(AbortSignal),
  })
  await act(async () =>
    resolve({
      items: [
        {
          id: 38,
          seller_id: 2,
          name: 'Dried lime',
          description: 'Tart fruit',
          origin: 'Matale',
          category: 'Fruit',
          pack_size: '100 g',
          price: '10.01',
          stock_quantity: 3,
          image_url: 'https://example.com/lime.jpg',
          is_active: true,
        },
      ],
      total: 1,
      page: 1,
      page_size: 20,
    }),
  )
  expect(
    within(screen.getByRole('heading', { name: 'Dried lime' })).getByRole(
      'link',
    ),
  ).toHaveAttribute('href', '/products/38')
  expect(screen.getByText(/10\.01/)).toBeVisible()
  fireEvent.error(screen.getByRole('img', { name: 'Dried lime' }))
  expect(
    screen.getByRole('img', { name: /photograph not available/ }),
  ).toBeVisible()
})
