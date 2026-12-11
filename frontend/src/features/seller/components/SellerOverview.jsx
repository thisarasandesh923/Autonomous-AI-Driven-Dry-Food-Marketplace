import { useCallback } from 'react'
import { Link } from '../../../components/Link'
import { RequestState } from '../../../components/marketplace/States'
import { useResource } from '../../../api/useResource'
import { orderApi } from '../../orders/api'
import { Amount, OrderDate } from '../../orders/OrderComponents'
import { statusLabel } from '../../orders/status'
import { livePrice, liveCurrency } from '../../catalogue/apiService'
import pantry from '../../../assets/island-ingredients.png'

function useFulfillments(get, sellerId, status, size) {
  const load = useCallback(
    (signal) =>
      orderApi.sellerOrders(get, { page: 1, page_size: size, status }, signal),
    [get, status, size],
  )
  return useResource(sellerId + ':' + status, load)
}
export function SellerOverview({ user, get, resource }) {
  const pending = useFulfillments(get, user.id, 'PENDING', 1)
  const recent = useFulfillments(get, user.id, '', 3)
  const inventory = resource.data?.inventory
  const first =
    !resource.loading &&
    !resource.error &&
    inventory?.length === 0 &&
    !recent.loading &&
    !recent.error &&
    recent.data?.total === 0
  const attention =
    inventory?.filter((p) => !p.is_active || !p.stock_quantity) || []
  const rest =
    inventory?.filter((p) => p.is_active && p.stock_quantity > 0).reverse() ||
    []
  const stock = inventory?.filter((p) => p.stock_quantity === 0).length
  const active = inventory?.filter((p) => p.is_active).length
  return (
    <>
      <header className="sc-hero">
        <div>
          <h1>Welcome, {user.name}</h1>
          <p>
            Manage your listings, keep track of stock and prepare orders for
            your customers.
          </p>
          <div className="sc-actions">
            <Link className="market-primary" href="/seller/products/new">
              {first ? 'Add your first product' : 'Add product'}
            </Link>
            <Link className="sc-link" href="/seller/products">
              Manage products
            </Link>
            <Link className="sc-link" href="/seller/orders">
              Manage fulfillments
            </Link>
          </div>
        </div>
        <img src={pantry} alt="" />
      </header>
      {first && (
        <section className="sc-start">
          <h2>Getting started</h2>
          <ol>
            <li>
              <strong>Create your first product</strong>Describe the food, its
              origin and the size of one pack.
            </li>
            <li>
              <strong>Make it available</strong>New listings are active. Enter
              stock so buyers can add packs to their cart.
            </li>
            <li>
              <strong>Receive an order</strong>After a buyer checks out, their
              order appears in Fulfillments.
            </li>
            <li>
              <strong>Prepare and send</strong>Open your fulfillment, confirm
              the order and update its progress through delivery.
            </li>
          </ol>
        </section>
      )}
      <div className="sc-columns">
        <section id="inventory" className="sc-panel">
          <h2>Inventory</h2>
          <RequestState {...resource}>
            {inventory && (
              <>
                <dl className="sc-metrics">
                  {[
                    ['Total products', inventory.length],
                    ['Active listings', active],
                    ['Inactive listings', inventory.length - active],
                    ['Out of stock', stock],
                  ].map(([label, count]) => (
                    <div key={label}>
                      <dt>{label}</dt>
                      <dd>{count}</dd>
                    </div>
                  ))}
                </dl>
                {inventory.length === 0 ? (
                  <>
                    <h3>No products yet</h3>
                    <p>
                      Your listings will appear in My Products after you publish
                      your first pack.
                    </p>
                  </>
                ) : (
                  <>
                    <h3>Listing overview</h3>
                    {attention.length > 0 && (
                      <p>
                        {attention.length}{' '}
                        {attention.length === 1
                          ? 'listing needs'
                          : 'listings need'}{' '}
                        attention. Inactive and out-of-stock listings appear
                        first.
                      </p>
                    )}
                    {[...attention, ...rest].slice(0, 4).map((p) => (
                      <article className="seller-row" key={p.id}>
                        <div>
                          <h4>{p.name}</h4>
                          <p>
                            {p.pack_size} · {p.stock_quantity} packs
                          </p>
                          <small>
                            Price {livePrice(p.price)}
                            {!liveCurrency && ' · currency not configured'}
                          </small>
                        </div>
                        <div>
                          <span className="sc-status">
                            {!p.is_active
                              ? 'Inactive'
                              : !p.stock_quantity
                                ? 'Out of stock'
                                : 'Active'}
                          </span>
                          <Link
                            className="sc-link"
                            href={'/seller/products/' + p.id + '/edit'}
                            aria-label={'Edit ' + p.name}
                          >
                            Edit
                          </Link>
                        </div>
                      </article>
                    ))}
                    <Link className="sc-link" href="/seller/products">
                      View all listings →
                    </Link>
                  </>
                )}
              </>
            )}
          </RequestState>
        </section>
        <section id="orders" className="sc-panel">
          <h2>Incoming fulfillments</h2>
          <p>A fulfillment is your portion of a customer’s order.</p>
          <RequestState {...pending}>
            {pending.data && (
              <p className="sc-pending">
                <strong>{pending.data.total}</strong> pending{' '}
                {pending.data.total === 1 ? 'fulfillment' : 'fulfillments'}
              </p>
            )}
          </RequestState>
          <h3>Recent fulfillments</h3>
          <RequestState {...recent}>
            {recent.data &&
              (recent.data.items.length ? (
                <ul className="sc-recent">
                  {recent.data.items.map((f) => (
                    <li key={f.id}>
                      <strong>Fulfillment #{f.id}</strong>
                      <span className="sc-status">{statusLabel(f.status)}</span>
                      <p>
                        Order #{f.order_id} · <OrderDate value={f.created_at} />
                      </p>
                      <p>
                        {f.items.map((item) => item.product_name).join(', ')}
                      </p>
                      <Amount value={f.subtotal} currency={f.currency} /> ·{' '}
                      <Link className="sc-link" href={'/seller/orders/' + f.id}>
                        View details
                      </Link>
                    </li>
                  ))}
                </ul>
              ) : (
                <p>
                  No fulfillments yet. New customer orders will appear here.
                </p>
              ))}
          </RequestState>
        </section>
      </div>
    </>
  )
}
