import { livePrice } from '../../features/catalogue/apiService'
import { useCallback, useEffect, useRef, useState } from 'react'
import { navigate } from '../../app/navigation'
import { Link } from '../../components/Link'
import { Notice, RequestState } from '../../components/marketplace/States'
import { CartSummary } from '../../features/cart/CartSummary'
import { cartItemIssue, useCart } from '../../features/cart/CartContext'
import { BuyerLayout } from '../../layouts/BuyerLayout'
import { useAuth } from '../../features/auth/AuthContext'
import { useResource } from '../../api/useResource'
import { orderApi } from '../../features/orders/api'
import { Amount } from '../../features/orders/OrderComponents'

const deliveryFields = [
  ['recipient_name', 'Recipient name', 150, 'name'],
  ['phone', 'Phone', 30, 'tel'],
  ['address_line_1', 'Address line 1', 255, 'address-line1'],
  ['address_line_2', 'Address line 2 (optional)', 255, 'address-line2'],
  ['city', 'City', 100, 'address-level2'],
  ['postal_code', 'Postal code', 30, 'postal-code'],
  ['country', 'Country', 100, 'country-name'],
]

export function CheckoutPage() {
  const cart = useCart()
  const { refresh } = cart
  const [failure, setFailure] = useState(null)
  const active = useRef(false)
  const recovering = cart.canRecoverCheckout && cart.data?.items.length === 0
  useEffect(() => {
    active.current = true
    refresh()
    return () => {
      active.current = false
    }
  }, [refresh])

  async function submit(event) {
    event.preventDefault()
    if (
      cart.pending ||
      (!cart.data?.items.length && !recovering) ||
      cart.data.items.some(cartItemIssue)
    )
      return
    const form = new FormData(event.currentTarget)
    const delivery = {}
    const fields = {}
    for (const [field, label, max] of deliveryFields) {
      const value = form.get(field).trim()
      if ((!value && field !== 'address_line_2') || value.length > max)
        fields[field] = `Enter a valid ${label.toLowerCase()}.`
      delivery[field] = value || null
    }
    if (
      delivery.phone &&
      (!/^\+?[\d\s().-]+$/.test(delivery.phone) ||
        delivery.phone.replace(/\D/g, '').length < 7)
    )
      fields.phone = 'Enter a phone number with at least seven digits.'
    if (Object.keys(fields).length) {
      setFailure({ message: 'Please check your delivery information.', fields })
      return
    }
    setFailure(null)
    try {
      const signature = cart.data.items.map(({ id, quantity }) => [
        id,
        quantity,
      ])
      const order = await cart.checkout(delivery, signature)
      if (active.current)
        navigate(`/buyer/checkout/confirmation/${order.id}`, { replace: true })
    } catch (error) {
      if (active.current) setFailure(error)
    }
  }

  return (
    <BuyerLayout>
      <h1>Checkout</h1>
      <Link href="/buyer/cart">Back to cart</Link>
      <RequestState
        loading={cart.loading}
        error={cart.error}
        retry={cart.refresh}
      >
        {cart.data &&
          (cart.data.items.length || recovering ? (
            <>
              {recovering ? (
                <Notice>
                  Enter the same delivery information to check whether your
                  previous order was placed.
                </Notice>
              ) : (
                <CartSummary data={cart.data} />
              )}
              {cart.data.items.some(cartItemIssue) ? (
                <Notice error>
                  Update or remove unavailable items in your cart.
                </Notice>
              ) : (
                <form className="market-panel max-w-xl" onSubmit={submit}>
                  <h2>Delivery information</h2>
                  <fieldset className="grid gap-3" disabled={cart.pending}>
                    <legend className="sr-only">Delivery address</legend>
                    {deliveryFields.map(
                      ([field, label, maxLength, autoComplete]) => {
                        const error = failure?.fields?.[field]
                        return (
                          <div key={field}>
                            <label className="grid gap-1">
                              {label}
                              <input
                                className="market-outline w-full text-left"
                                name={field}
                                type={field === 'phone' ? 'tel' : 'text'}
                                autoComplete={autoComplete}
                                maxLength={maxLength}
                                required={field !== 'address_line_2'}
                                aria-invalid={Boolean(error)}
                                aria-describedby={
                                  error ? `${field}-error` : undefined
                                }
                              />
                            </label>
                            {error && (
                              <small id={`${field}-error`}>{error}</small>
                            )}
                          </div>
                        )
                      },
                    )}
                  </fieldset>
                  <h2>Payment</h2>
                  <p>Test payment is simulated. No money will be charged.</p>
                  {failure && <Notice error>{failure.message}</Notice>}
                  <button className="market-primary" disabled={cart.pending}>
                    {cart.pending
                      ? 'Submitting order…'
                      : recovering
                        ? 'Recover order'
                        : 'Confirm order'}
                  </button>
                </form>
              )}
            </>
          ) : (
            <>
              {failure && <Notice error>{failure.message}</Notice>}
              <Notice>Your cart is empty.</Notice>
            </>
          ))}
      </RequestState>
    </BuyerLayout>
  )
}

export function CheckoutConfirmationPage({ orderId }) {
  const { confirmedOrder } = useCart()
  const { get } = useAuth()
  const cached = String(confirmedOrder?.id) === orderId ? confirmedOrder : null
  const fetcher = useCallback(
    (signal) =>
      cached
        ? Promise.resolve(cached)
        : orderApi.buyerOrder(get, orderId, signal),
    [cached, get, orderId],
  )
  const resource = useResource(orderId, fetcher)
  const order = cached || (!resource.loading && resource.data)
  return (
    <BuyerLayout>
      <h1>{order ? `Order #${order.id} created` : 'Order confirmation'}</h1>
      <RequestState
        loading={!cached && resource.loading}
        error={resource.error}
        retry={resource.retry}
      >
        {order && (
          <>
            <Notice>
              Order total{' '}
              {order.currency ? (
                <Amount value={order.total_price} currency={order.currency} />
              ) : (
                livePrice(order.total_price)
              )}
              . Test payment status {order.payment_status}.
            </Notice>
            <Link className="market-outline" href={`/buyer/orders/${order.id}`}>
              View order details
            </Link>
          </>
        )}
      </RequestState>
      <Link className="market-outline" href="/products">
        Continue shopping
      </Link>
    </BuyerLayout>
  )
}
