import { useLayoutEffect } from 'react'
import { BuyerLayout } from '../../layouts/BuyerLayout'
import { Link } from '../../components/Link'
import { Notice, RequestState } from '../../components/marketplace/States'
import { CartSummary } from '../../features/cart/CartSummary'
import { cartItemIssue, useCart } from '../../features/cart/CartContext'

export function CartPage() {
  const cart = useCart()
  const { refresh, lastConfirmedCart } = cart
  useLayoutEffect(() => {
    refresh()
  }, [refresh])
  return (
    <BuyerLayout>
      <title>Shopping cart · DryLeaf</title>
      <header className="buyer-section-head buyer-page-head">
        <h1>Shopping cart</h1>
        <Link className="buyer-link" href="/products">
          Continue shopping
        </Link>
      </header>
      {cart.canRecoverCheckout && (
        <Notice>
          A previous checkout needs confirmation.{' '}
          <Link href="/buyer/checkout">Recover checkout</Link>
        </Notice>
      )}
      <RequestState
        loading={cart.loading && !lastConfirmedCart}
        error={cart.error}
        retry={refresh}
      >
        {lastConfirmedCart &&
          (lastConfirmedCart.items.length ? (
            <>
              {cart.loading && <p role="status">Updating cart…</p>}
              <CartSummary data={lastConfirmedCart} editable />
              {lastConfirmedCart.items.some(cartItemIssue) ? (
                <Notice>
                  Update or remove unavailable items before checking out.
                </Notice>
              ) : (
                !cart.loading &&
                !cart.pending &&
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
