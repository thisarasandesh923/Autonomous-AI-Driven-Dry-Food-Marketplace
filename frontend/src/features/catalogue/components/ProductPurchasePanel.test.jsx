import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { expect, it, vi } from 'vitest'
import { ProductPurchasePanel } from './ProductPurchasePanel'

const product = {
  id: 42,
  seller_id: 9,
  seller: { id: 9, name: 'Test seller' },
  name: 'Dried fruit',
  description: 'Fruit slices',
  category: 'Fruit',
  origin: 'Matale',
  pack_size: '250 g',
  price: '12.50',
  image_url: null,
  stock_quantity: 2,
  is_active: true,
}

it('hands only the canonical ID and selected quantity to the cart owner', async () => {
  const user = userEvent.setup()
  const onAddToCart = vi.fn()
  const { rerender } = render(
    <ProductPurchasePanel product={product} onAddToCart={onAddToCart} />,
  )
  expect(
    screen.getByRole('button', { name: 'Decrease quantity' }),
  ).toBeDisabled()
  await user.click(screen.getByRole('button', { name: 'Increase quantity' }))
  expect(
    screen.getByRole('button', { name: 'Increase quantity' }),
  ).toBeDisabled()
  await user.click(screen.getByRole('button', { name: 'Add to cart' }))
  expect(onAddToCart.mock.calls).toEqual([[{ product_id: 42, quantity: 2 }]])
  rerender(
    <ProductPurchasePanel
      product={product}
      onAddToCart={onAddToCart}
      cartPending
    />,
  )
  expect(screen.getByRole('button', { name: 'Adding to cart…' })).toBeDisabled()
  rerender(
    <ProductPurchasePanel
      product={{ ...product, stock_quantity: 1 }}
      onAddToCart={onAddToCart}
    />,
  )
  expect(screen.getByLabelText('Quantity')).toHaveTextContent('1')
  await user.click(screen.getByRole('button', { name: 'Add to cart' }))
  expect(onAddToCart).toHaveBeenLastCalledWith({ product_id: 42, quantity: 1 })
})

it.each([{ stock_quantity: 0 }, { is_active: false }])(
  'disables unavailable purchases (%o)',
  (overrides) => {
    render(
      <ProductPurchasePanel
        product={{ ...product, ...overrides }}
        onAddToCart={vi.fn()}
      />,
    )
    expect(screen.getByLabelText('Quantity')).toHaveTextContent('0')
    expect(
      screen.getByRole('button', { name: 'Increase quantity' }),
    ).toBeDisabled()
    expect(screen.getByRole('button', { name: 'Add to cart' })).toBeDisabled()
  },
)
