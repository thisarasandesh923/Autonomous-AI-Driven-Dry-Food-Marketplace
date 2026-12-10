import { useLayoutEffect } from 'react'
import { BuyerLayout } from '../../layouts/BuyerLayout'
import { Link } from '../../components/Link'
import { Notice, RequestState } from '../../components/marketplace/States'
import { CartSummary } from '../../features/cart/CartSummary'
import { cartItemIssue, useCart } from '../../features/cart/CartContext'

export function CartPage() {
  const cart = useCart()
  const { refresh } = cart
  useLayoutEffect(() => {
    refresh()
  }, [refresh])
  return (
    <BuyerLayout>
      <h1>Shopping cart</h1>
      {cart.canRecoverCheckout && (
        <Notice>
          A previous checkout needs confirmation.{' '}
          <Link href="/buyer/checkout">Recover checkout</Link>
        </Notice>
      )}
      <RequestState loading={cart.loading} error={cart.error} retry={refresh}>
        {cart.data &&
          (cart.data.items.length ? (
            <>
              <CartSummary data={cart.data} editable />
              {cart.data.items.some(cartItemIssue) ? (
                <Notice>
                  Update or remove unavailable items before checking out.
                </Notice>
              ) : (
                !cart.canRecoverCheckout && (
                  <Link className="market-primary" href="/buyer/checkout">
                    Proceed to checkout
                  </Link>
                )
              )}
            </>
          ) : (
            <Notice>
              Your cart is empty. <Link href="/products">Browse products</Link>
            </Notice>
          ))}
      </RequestState>
    </BuyerLayout>
  )
}
