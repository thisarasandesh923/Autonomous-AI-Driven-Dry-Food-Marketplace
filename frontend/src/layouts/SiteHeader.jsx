import { useEffect, useId, useRef, useState } from 'react'
import { useAuth, dashboardPath } from '../features/auth/AuthContext'
import { useCart } from '../features/cart/CartContext'
import { useLocation, authHref, navigate } from '../app/navigation'
import { BrandLogo } from '../components/BrandLogo'
import { Link } from '../components/Link'

const publicLinks = [
  ['/', 'Home'],
  ['/products', 'Shop products'],
  ['/#how-it-works', 'How it works'],
  ['/register?role=seller', 'Become a seller'],
]
const buyerLinks = [
  ['/buyer/dashboard', 'Overview'],
  ['/products', 'Shop'],
  ['/buyer/orders', 'My orders'],
]
const sellerLinks = [
  ['/seller/dashboard', 'Overview'],
  ['/seller/products', 'My Products'],
  ['/seller/products/new', 'Add Product'],
  ['/seller/orders', 'Fulfillments'],
]

export function SiteHeader({ returnTo }) {
  const auth = useAuth()
  const role = auth?.user?.role
  const cart = useCart()
  const location = useLocation()
  const path = location.split(/[?#]/)[0]
  const [open, setOpen] = useState(false)
  const trigger = useRef(null)
  const navId = useId()
  function close() {
    setOpen(false)
    trigger.current?.focus()
  }
  useEffect(() => {
    if (!open) return
    function escape(event) {
      if (event.key === 'Escape') close()
    }
    const desktop = window.matchMedia?.('(min-width: 961px)')
    function onResize(event) {
      if (event.matches) setOpen(false)
    }
    desktop?.addEventListener('change', onResize)
    window.addEventListener('keydown', escape)
    window.addEventListener('popstate', close)
    return () => {
      desktop?.removeEventListener('change', onResize)
      window.removeEventListener('keydown', escape)
      window.removeEventListener('popstate', close)
    }
  }, [open])
  const links =
    role === 'seller'
      ? sellerLinks
      : role === 'buyer'
        ? buyerLinks
        : publicLinks
  const accountUrl = (url) => authHref(url, returnTo)
  function current(url) {
    if (
      url === location ||
      (!url.includes('?') &&
        !url.includes('#') &&
        url === path &&
        !(url === '/' && location.includes('#')))
    )
      return 'page'
    if (
      (url === '/seller/orders' ||
        url === '/buyer/orders' ||
        url === '/products') &&
      path.startsWith(url + '/')
    )
      return 'location'
    if (url === '/seller/products' && path.endsWith('/edit')) return 'location'
    if (
      url.includes('role=seller') &&
      path === '/register' &&
      new URLSearchParams(window.location.search).get('role') === 'seller'
    )
      return 'page'
  }
  return (
    <header
      className="dl-header"
      onClick={(event) => {
        if (open && event.target.closest('a')) {
          close()
          requestAnimationFrame(() =>
            document
              .querySelector('.dl-menu-button')
              ?.focus({ preventScroll: true }),
          )
        }
      }}
    >
      <div className="dl-width dl-header-row">
        <BrandLogo href={role ? dashboardPath(role) : '/'} />
        <button
          type="button"
          ref={trigger}
          className="dl-menu-button"
          aria-label={open ? 'Close menu' : 'Menu'}
          aria-expanded={open}
          aria-controls={navId}
          onClick={() => (open ? close() : setOpen(true))}
        >
          <span aria-hidden="true">{open ? '×' : '☰'}</span>
        </button>
        <nav
          id={navId}
          data-open={open}
          className="dl-nav"
          aria-label={
            role === 'seller'
              ? 'Seller workspace'
              : role === 'buyer'
                ? 'Buyer navigation'
                : 'Main navigation'
          }
        >
          {links.map(([url, label]) => (
            <Link
              key={url}
              aria-current={current(url)}
              href={url.startsWith('/register') ? accountUrl(url) : url}
            >
              {label}
            </Link>
          ))}
        </nav>
        <div className="dl-header-actions">
          {role === 'buyer' && (
            <Link
              href="/buyer/cart"
              aria-current={current('/buyer/cart')}
              aria-label={
                cart?.data
                  ? `Shopping cart, ${cart.data.total_quantity} packs`
                  : 'Shopping cart'
              }
            >
              Cart{cart?.data && ` (${cart.data.total_quantity})`}
            </Link>
          )}
          {role ? (
            <button
              type="button"
              onClick={() => {
                auth.logout()
                navigate('/login', { replace: true })
              }}
            >
              Log out
            </button>
          ) : (
            <>
              <Link
                aria-current={current('/login')}
                href={accountUrl('/login')}
              >
                Sign in
              </Link>
              <Link
                className="dl-button"
                aria-current={
                  path === '/register' && !location.includes('role=seller')
                    ? 'page'
                    : undefined
                }
                href={accountUrl('/register')}
              >
                Create account
              </Link>
            </>
          )}
        </div>
      </div>
    </header>
  )
}
