import { Link } from '../components/Link'
import { Icon } from '../components/marketplace/Icon'
import { UnavailableButton } from '../components/marketplace/States'
import { useLocation } from '../app/navigation'
import { useCart } from '../features/cart/CartContext'
import { useAuth } from '../features/auth/AuthContext'
import { demoEnabled } from '../config/dataMode'
import { DemoBanner } from '../components/marketplace/DemoBanner'

export function MarketplaceHeader({ seller = false }) {
  const auth = useAuth()
  const cart = useCart()
  const path = useLocation().split(/[?#]/)[0].replace(/\/+$/, '')
  const orders = /^\/buyer\/orders(?:\/|$)/.test(path)
  const shopping = /^\/products(?:\/|$)/.test(path)
  return (
    <header className="market-header">
      <div className="market-container market-header-inner">
        <Link href="/products" className="market-brand">
          <Icon name="leaf" size={28} />
          Ceylon Pantry
        </Link>
        {!seller && (
          <nav aria-label="Buyer navigation">
            <Link href="/products">Explore</Link>
            <Link href="/products" aria-current={shopping ? 'page' : undefined}>
              Shop pantry
            </Link>
            {auth.user?.role === 'buyer' && (
              <Link
                href="/buyer/orders"
                aria-current={orders ? 'page' : undefined}
              >
                My Orders
              </Link>
            )}
            <UnavailableButton>Our makers</UnavailableButton>
          </nav>
        )}
        <div className="market-header-actions">
          {demoEnabled && (
            <span className="market-destination">
              <Icon name="pin" /> United Kingdom
            </span>
          )}
          <Link href="/products" aria-label="Search products">
            <Icon name="search" />
          </Link>
          <Link
            href={auth.user ? `/${auth.user.role}/dashboard` : '/login'}
            aria-label="Your account"
          >
            <Icon name="user" />
          </Link>
          {!seller && auth.user?.role === 'buyer' && (
            <Link
              href="/buyer/cart"
              aria-current={path === '/buyer/cart' ? 'page' : undefined}
              aria-label={
                cart?.data
                  ? `Shopping cart, ${cart.data.total_quantity} packs`
                  : 'Shopping cart'
              }
            >
              <Icon name="bag" />
              {cart?.data?.total_quantity}
            </Link>
          )}
          {auth.user && (
            <button className="market-text" onClick={auth.logout}>
              Log out
            </button>
          )}
        </div>
      </div>
    </header>
  )
}
export function BuyerLayout({ children }) {
  return (
    <div className="marketplace">
      <a className="market-skip" href="#market-main">
        Skip to content
      </a>
      <div className="market-topbar">
        <div className="market-container">
          <span>A little island. A generous pantry.</span>
          {demoEnabled && <span>USD · United Kingdom destination</span>}
        </div>
      </div>
      <MarketplaceHeader />
      {demoEnabled && <DemoBanner />}
      <main id="market-main" className="market-container market-main">
        {children}
      </main>
      <footer className="market-footer">
        <div className="market-container">
          <Link className="market-brand" href="/products">
            Ceylon Pantry
          </Link>
          <span>
            Help & shipping · Our makers · Privacy & terms{' '}
            <small>Coming in a future phase</small>
          </span>
          {demoEnabled && <span>United Kingdom · USD</span>}
        </div>
      </footer>
    </div>
  )
}
