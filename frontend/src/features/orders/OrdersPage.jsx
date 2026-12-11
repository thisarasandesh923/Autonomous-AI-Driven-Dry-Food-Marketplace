import { useCallback, useState } from 'react'
import { useResource } from '../../api/useResource'
import { Link } from '../../components/Link'
import { useAuth } from '../auth/AuthContext'
import { orderApi } from './api'
import { Amount, OrderDate, OrderLayout, OrderState } from './OrderComponents'
import { progress, statusLabel } from './status'

function OrdersPage({ seller = false }) {
  const { get } = useAuth()
  const [page, setPage] = useState(1)
  const [status, setStatus] = useState('')
  const fetcher = useCallback(
    (signal) =>
      seller
        ? orderApi.sellerOrders(get, { page, status }, signal)
        : orderApi.buyerOrders(get, { page }, signal),
    [get, page, seller, status],
  )
  const resource = useResource(`${page}:${status}`, fetcher)
  const base = seller ? '/seller/orders' : '/buyer/orders'

  return (
    <OrderLayout seller={seller}>
      <h1>{seller ? 'Orders' : 'My Orders'}</h1>
      {!seller && (
        <>
          <title>My orders · DryLeaf</title>
          <p className="buyer-lead">
            Review your purchases and track each seller’s fulfillment.
          </p>
        </>
      )}
      {seller && (
        <label className="orders-filter">
          Fulfillment status
          <select
            value={status}
            onChange={(event) => {
              setStatus(event.target.value)
              setPage(1)
            }}
          >
            <option value="">All statuses</option>
            {[...progress, 'CANCELLED'].map((value) => (
              <option key={value} value={value}>
                {statusLabel(value)}
              </option>
            ))}
          </select>
        </label>
      )}
      <OrderState resource={resource}>
        {(data) => (
          <>
            {data.items.length === 0 && (
              <div className={seller ? undefined : 'buyer-surface'}>
                <p>No orders to show.</p>
                {!seller && (
                  <Link className="buyer-link" href="/products">
                    Continue shopping →
                  </Link>
                )}
              </div>
            )}
            <ul className="orders-list">
              {data.items.map((item) => (
                <li key={item.id} className="order-card">
                  <div>
                    <h2>Order #{seller ? item.order_id : item.id}</h2>
                    {seller && <p>Fulfillment #{item.id}</p>}
                    <p>
                      <OrderDate value={item.created_at} />
                    </p>
                    <p>
                      {seller
                        ? item.items
                            .map((entry) => entry.product_name)
                            .join(', ')
                        : item.product_names.join(', ')}
                    </p>
                  </div>
                  <div>
                    <p>
                      <strong className={seller ? undefined : 'buyer-status'}>
                        {statusLabel(item.status)}
                      </strong>
                    </p>
                    {!seller && (
                      <p>Test payment · {statusLabel(item.payment_status)}</p>
                    )}
                    <p>
                      <Amount
                        value={seller ? item.subtotal : item.total_price}
                        currency={item.currency}
                      />
                    </p>
                    <Link
                      className="market-outline"
                      href={`${base}/${item.id}`}
                    >
                      View details
                    </Link>
                  </div>
                </li>
              ))}
            </ul>
            {(data.total > data.page_size || page > 1) && (
              <nav className="orders-actions" aria-label="Order pages">
                <button
                  type="button"
                  className="market-outline"
                  disabled={page === 1}
                  onClick={() => setPage(page - 1)}
                >
                  Previous
                </button>
                <span>Page {page}</span>
                <button
                  type="button"
                  className="market-outline"
                  disabled={page * data.page_size >= data.total}
                  onClick={() => setPage(page + 1)}
                >
                  Next
                </button>
              </nav>
            )}
          </>
        )}
      </OrderState>
    </OrderLayout>
  )
}

export function BuyerOrdersPage() {
  return <OrdersPage />
}

export function SellerOrdersPage() {
  return <OrdersPage seller />
}
