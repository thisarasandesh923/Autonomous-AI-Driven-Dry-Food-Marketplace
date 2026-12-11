import { useCallback, useEffect, useRef, useState } from 'react'
import { useResource } from '../../api/useResource'
import { Link } from '../../components/Link'
import { Notice } from '../../components/marketplace/States'
import { useAuth } from '../auth/AuthContext'
import { orderApi } from './api'
import {
  Amount,
  DeliveryAddress,
  OrderDate,
  OrderItems,
  OrderLayout,
  OrderState,
} from './OrderComponents'
import { progress, statusLabel } from './status'

const nextActions = {
  PENDING: ['CONFIRMED', 'CANCELLED'],
  CONFIRMED: ['PROCESSING', 'CANCELLED'],
  PROCESSING: ['SHIPPED'],
  SHIPPED: ['DELIVERED'],
}

const actionLabels = {
  CONFIRMED: 'Confirm order',
  PROCESSING: 'Start processing',
  SHIPPED: 'Mark shipped',
  DELIVERED: 'Mark delivered',
  CANCELLED: 'Cancel fulfillment',
}

function FulfillmentProgress({ fulfillment, currency }) {
  return (
    <section className="order-card order-tracking">
      <h3>
        Seller #{fulfillment.seller_id} · Fulfillment #{fulfillment.id}
      </h3>
      {fulfillment.status === 'CANCELLED' ? (
        <p>
          Cancelled <OrderDate value={fulfillment.cancelled_at} />
        </p>
      ) : (
        <ol className="order-progress">
          {progress.map((step) => (
            <li
              key={step}
              className={
                progress.indexOf(step) < progress.indexOf(fulfillment.status)
                  ? 'step-reached'
                  : undefined
              }
              aria-current={fulfillment.status === step ? 'step' : undefined}
            >
              {statusLabel(step)}
            </li>
          ))}
        </ol>
      )}
      <OrderItems items={fulfillment.items} currency={currency} />
      <p>
        Seller subtotal{' '}
        <strong>
          <Amount value={fulfillment.subtotal} currency={currency} />
        </strong>
      </p>
    </section>
  )
}

export function BuyerOrderDetailsPage({ id }) {
  const { get } = useAuth()
  const fetcher = useCallback(
    (signal) => orderApi.buyerOrder(get, id, signal),
    [get, id],
  )
  const resource = useResource(id, fetcher)

  return (
    <OrderLayout>
      <title>{`Order #${id} · DryLeaf`}</title>
      <Link className="buyer-link" href="/buyer/orders">
        Back to My Orders
      </Link>
      <h1>Order #{id}</h1>
      <OrderState resource={resource}>
        {(order) => (
          <>
            <div className="buyer-order-overview buyer-surface">
              <div>
                <p>
                  Placed <OrderDate value={order.created_at} />
                </p>
                <p>
                  Order status{' '}
                  <strong className="buyer-status">
                    {statusLabel(order.status)}
                  </strong>
                </p>
                <p>
                  Original total{' '}
                  <strong>
                    <Amount
                      value={order.total_price}
                      currency={order.currency}
                    />
                  </strong>
                </p>
                <p>Test payment · {statusLabel(order.payment_status)}</p>
              </div>
              <DeliveryAddress delivery={order.delivery} />
            </div>
            <section>
              <h2>Fulfillment tracking</h2>
              <p>
                Each seller fulfills their part of this order. The order status
                summarizes all fulfillments.
              </p>
              {order.status === 'PARTIALLY_CANCELLED' && (
                <p>
                  Some fulfillments were delivered and others were cancelled.
                  The original total records the order as placed.
                </p>
              )}
              <div className="orders-actions">
                <button
                  type="button"
                  className="market-outline"
                  onClick={resource.retry}
                >
                  Refresh status
                </button>
                <Link className="market-outline" href="/products">
                  Continue shopping
                </Link>
              </div>
              <div className="orders-list">
                {order.fulfillments.map((fulfillment) => (
                  <FulfillmentProgress
                    key={fulfillment.id}
                    fulfillment={fulfillment}
                    currency={order.currency}
                  />
                ))}
              </div>
            </section>
          </>
        )}
      </OrderState>
    </OrderLayout>
  )
}

export function SellerOrderDetailsPage({ id }) {
  const { get, request } = useAuth()
  const [revision, setRevision] = useState(0)
  const fetcher = useCallback(
    (signal) => orderApi.sellerOrder(get, id, signal),
    [get, id],
  )
  const resource = useResource(`${id}:${revision}`, fetcher)
  const pending = useRef(false)
  const [saving, setSaving] = useState(false)
  const [confirming, setConfirming] = useState(false)
  const dialog = useRef(null)
  useEffect(() => {
    if (confirming) dialog.current?.showModal()
  }, [confirming])
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')

  async function update(status) {
    if (pending.current) return
    pending.current = true
    setSaving(true)
    setError('')
    setSuccess('')
    try {
      const updated = await orderApi.updateStatus(request, id, status)
      setSuccess(`Fulfillment updated to ${statusLabel(updated.status)}.`)
      setRevision((value) => value + 1)
    } catch (failure) {
      setError(failure.message)
      if (failure.status === 409) setRevision((value) => value + 1)
    } finally {
      if (dialog.current?.open) dialog.current.close()
      setConfirming(false)
      setSaving(false)
      pending.current = false
    }
  }

  return (
    <OrderLayout seller>
      <title>{`Fulfillment #${id} · Seller Center`}</title>
      <Link className="sc-link" href="/seller/orders">
        Back to fulfillments
      </Link>
      <h1>Fulfillment #{id}</h1>
      {error && <Notice error>{error}</Notice>}
      {success && <Notice>{success}</Notice>}
      <OrderState resource={resource}>
        {(fulfillment) => (
          <div className="sc-fulfillment">
            <section className="sc-panel">
              <h2>Fulfillment summary</h2>
              <p>
                Order #{fulfillment.order_id} ·{' '}
                <OrderDate value={fulfillment.created_at} />
              </p>
              <p>
                Status{' '}
                <strong className="sc-status">
                  {statusLabel(fulfillment.status)}
                </strong>
              </p>
              <p>
                {
                  {
                    PENDING:
                      'Review the packs and delivery address, then confirm you can fill this order.',
                    CONFIRMED:
                      'Start processing when you begin preparing the packs.',
                    PROCESSING:
                      'Mark shipped when the parcel has been dispatched.',
                    SHIPPED:
                      'Mark delivered after the customer receives the parcel.',
                    DELIVERED: 'Delivery is complete.',
                    CANCELLED: 'This fulfillment has been cancelled.',
                  }[fulfillment.status]
                }
              </p>
              <p>Payment status is unavailable in the seller record.</p>
            </section>
            <section className="sc-panel">
              <DeliveryAddress delivery={fulfillment.delivery} />
            </section>
            <section className="sc-panel sc-wide">
              <h2>Products to fulfill</h2>
              <OrderItems
                items={fulfillment.items}
                currency={fulfillment.currency}
              />
              <p>
                Seller subtotal{' '}
                <strong>
                  <Amount
                    value={fulfillment.subtotal}
                    currency={fulfillment.currency}
                  />
                </strong>
              </p>
            </section>
            {confirming && (
              <dialog
                className="sc-dialog"
                ref={dialog}
                aria-labelledby="sc-cancel-title"
                onCancel={(e) => {
                  if (saving) e.preventDefault()
                }}
                onClose={() => setConfirming(false)}
              >
                <h2 id="sc-cancel-title">Cancel fulfillment #{id}?</h2>
                <p>
                  Cancelling returns these packs to inventory and ends this
                  fulfillment.
                </p>
                <div className="orders-actions">
                  <button
                    type="button"
                    className="market-outline"
                    disabled={saving}
                    onClick={() => dialog.current?.close()}
                  >
                    Keep fulfillment
                  </button>
                  <button
                    type="button"
                    className="market-outline"
                    disabled={saving}
                    onClick={() => update('CANCELLED')}
                  >
                    Confirm cancellation
                  </button>
                </div>
              </dialog>
            )}
            <div className="orders-actions sc-wide">
              {nextActions[fulfillment.status]?.map((status) => (
                <button
                  type="button"
                  className={
                    status === 'CANCELLED' ? 'market-outline' : 'market-primary'
                  }
                  key={status}
                  disabled={saving}
                  onClick={() =>
                    status === 'CANCELLED'
                      ? setConfirming(true)
                      : update(status)
                  }
                >
                  {actionLabels[status]}
                </button>
              ))}
            </div>
          </div>
        )}
      </OrderState>
    </OrderLayout>
  )
}
