import { useCallback } from 'react'
import { useResource } from '../api/useResource'
import { Link } from '../components/Link'
import { RequestState } from '../components/marketplace/States'
import { demoEnabled } from '../config/dataMode'
import { useAuth } from '../features/auth/AuthContext'
import { useCart } from '../features/cart/CartContext'
import {
  httpCatalogue,
  livePrice,
  liveCurrency,
} from '../features/catalogue/apiService'
import { ProductCard } from '../features/catalogue/components/ProductCard'
import { orderApi } from '../features/orders/api'
import { Amount, OrderDate } from '../features/orders/OrderComponents'
import { statusLabel } from '../features/orders/status'
import { BuyerLayout } from '../layouts/BuyerLayout'
import pantryPhoto from '../assets/island-ingredients.png'

function LatestProducts({ get }) {
  const load = useCallback(
    (signal) => httpCatalogue.list('sort=newest&page_size=3', signal, get),
    [get],
  )
  const products = useResource('latest', load)
  return (
    <section className="buyer-discover">
      <header className="buyer-section-head">
        <h2>Recently listed</h2>
        <Link href="/products">Shop all products →</Link>
      </header>
      <RequestState {...products}>
        {products.data?.items.length ? (
          <div className="product-grid">
            {products.data.items.map((product) => (
              <ProductCard key={product.id} product={product} />
            ))}
          </div>
        ) : (
          <p>No products are listed yet.</p>
        )}
      </RequestState>
    </section>
  )
}

export function DashboardPage() {
  const { user, get } = useAuth()
  const cart = useCart()
  const load = useCallback(
    (signal) => orderApi.buyerOrders(get, { page: 1, page_size: 3 }, signal),
    [get],
  )
  const orders = useResource(user.id, load)
  return (
    <BuyerLayout>
      <title>Buyer overview · DryLeaf</title>
      <header className="buyer-welcome">
        <div>
          <h1>Welcome, {user.name}</h1>
          <p>Find your next pantry staple or pick up where you left off.</p>
          <Link href="/products" className="market-primary">
            Continue shopping
          </Link>
        </div>
        <img src={pantryPhoto} alt="" />
      </header>
      <div className="buyer-overview">
        <section className="buyer-surface">
          <h2>Your cart</h2>
          <RequestState
            loading={cart.loading}
            error={cart.error}
            retry={cart.refresh}
          >
            {cart.data &&
              (cart.data.items.length ? (
                <>
                  <p>
                    {cart.data.total_items} product{' '}
                    {cart.data.total_items === 1 ? 'line' : 'lines'} ·{' '}
                    {cart.data.total_quantity}{' '}
                    {cart.data.total_quantity === 1 ? 'pack' : 'packs'}
                  </p>
                  <strong className="buyer-amount">
                    {livePrice(cart.data.total_price)}
                  </strong>
                  {!liveCurrency && <small>Listing currency unconfirmed</small>}
                </>
              ) : (
                <p>
                  Your cart is empty. Choose a product and add the packs you
                  need.
                </p>
              ))}
            <Link className="buyer-link" href="/buyer/cart">
              View cart →
            </Link>
          </RequestState>
        </section>
        <section className="buyer-surface">
          <header className="buyer-section-head">
            <h2>Recent orders</h2>
            <Link href="/buyer/orders">Order history →</Link>
          </header>
          <RequestState {...orders}>
            {orders.data && (
              <>
                <p>
                  {orders.data.total}{' '}
                  {orders.data.total === 1 ? 'order' : 'orders'} in total
                </p>
                {orders.data.items.length ? (
                  <ul className="buyer-recent">
                    {orders.data.items.map((order) => (
                      <li key={order.id}>
                        <Link href={'/buyer/orders/' + order.id}>
                          Order #{order.id}
                        </Link>
                        <OrderDate value={order.created_at} />
                        <span className="buyer-status">
                          {statusLabel(order.status)}
                        </span>
                        <Amount
                          currency={order.currency}
                          value={order.total_price}
                        />
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p>
                    After checkout, you can track each seller’s fulfillment
                    here.
                  </p>
                )}
              </>
            )}
          </RequestState>
        </section>
      </div>
      {!demoEnabled && <LatestProducts get={get} />}
    </BuyerLayout>
  )
}
