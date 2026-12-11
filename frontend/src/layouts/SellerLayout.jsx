import { SiteHeader } from './SiteHeader'
import { Link } from '../components/Link'
import './seller-center.css'
import { Icon } from '../components/marketplace/Icon'
import { useLocation } from '../app/navigation'
import { DemoBanner } from '../components/marketplace/DemoBanner'
export function SellerLayout({ profile, user, children, isDemo }) {
  const location = useLocation()
  const path = location.split(/[?#]/)[0].replace(/\/+$/, '')
  const active = location.split('#')[1] || 'overview'
  const dashboard = isDemo || path === '/seller/dashboard'
  if (!isDemo)
    return (
      <div className="marketplace seller-center">
        <a className="market-skip" href="#seller-main">
          Skip to seller content
        </a>
        <SiteHeader />
        <div className="sc-container">
          <div className="sc-context">
            <Link href="/seller/dashboard">Seller Center</Link>
            <span>{user.email}</span>
          </div>
          <main id="seller-main" tabIndex={-1}>
            {children}
          </main>
        </div>
      </div>
    )
  return (
    <div className="marketplace seller-workspace">
      <a className="market-skip" href="#seller-main">
        Skip to seller content
      </a>
      <SiteHeader />
      {isDemo && <DemoBanner />}
      <div className="market-container seller-shell">
        <aside className="seller-sidebar">
          <p className="market-eyebrow">
            <Icon name="shop" />
            Seller dashboard
          </p>
          <h2>{profile?.name || user.name}</h2>
          <p>
            {profile?.location || 'Business profile not available'} ·{' '}
            {profile
              ? profile.approved
                ? 'Approved seller'
                : 'Pending approval'
              : 'Not configured'}
          </p>
          <p>{user.email}</p>
          <small>
            {isDemo
              ? 'Illustrative demonstration data'
              : 'Your own seller account'}
          </small>
          {dashboard && (
            <nav aria-label="Seller dashboard sections">
              <a
                className={active === 'overview' ? 'active' : ''}
                aria-current={active === 'overview' ? 'location' : undefined}
                href="#overview"
              >
                <span aria-hidden="true">◉</span> <span>Overview</span>
              </a>
              <a
                className={active === 'orders' ? 'active' : ''}
                aria-current={active === 'orders' ? 'location' : undefined}
                href="#orders"
              >
                <span aria-hidden="true">◇</span>{' '}
                <span>{isDemo ? 'Orders' : 'Order summary'}</span>
              </a>
              <a
                className={active === 'inventory' ? 'active' : ''}
                aria-current={active === 'inventory' ? 'location' : undefined}
                href="#inventory"
              >
                <span aria-hidden="true">▢</span> <span>Products</span>
              </a>
              <a
                className={active === 'forecasting' ? 'active' : ''}
                aria-current={active === 'forecasting' ? 'location' : undefined}
                href="#forecasting"
              >
                <span aria-hidden="true">✧</span> <span>Forecasting</span>
              </a>
            </nav>
          )}
          {isDemo && (
            <div className="market-notice">
              <strong>Read-only workspace</strong>
              <p>
                Overview of your products and available business data. Editing
                and order processing are not available in this phase.
              </p>
            </div>
          )}
        </aside>
        <main id="seller-main">{children}</main>
      </div>
    </div>
  )
}
