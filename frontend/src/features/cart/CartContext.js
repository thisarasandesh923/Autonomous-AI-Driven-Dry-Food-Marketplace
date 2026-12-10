import { createContext, useContext } from 'react'

export const CartContext = createContext(null)
export const useCart = () => useContext(CartContext)

export function cartItemIssue(item) {
  if (!item.product.is_active) return 'This product is no longer available.'
  if (!item.product.stock_quantity) return 'This product is out of stock.'
  if (item.quantity > item.product.stock_quantity)
    return `Only ${item.product.stock_quantity} packs are available.`
  return ''
}

export const cartMoney = new Intl.NumberFormat('en-US', {
  style: 'currency',
  currency: 'USD',
})
