import { lazy, Suspense, useEffect, useState } from 'react'
import { LoginPage } from '../pages/LoginPage'
import {
  ForgotPasswordPage,
  ResetPasswordPage,
} from '../pages/PasswordRecoveryPages'
import { recoveryEnabled } from '../features/auth/passwordRecovery'
import { HomePage } from '../pages/HomePage'
import { RegisterPage } from '../pages/RegisterPage'
import { DashboardPage } from '../pages/DashboardPage'
import { CartProvider } from '../features/cart/CartProvider'
import { CartPage } from '../pages/buyer/CartPage'
import {
  CheckoutPage,
  CheckoutConfirmationPage,
} from '../pages/buyer/CheckoutPage'
import { useCart } from '../features/cart/CartContext'
import { CataloguePage } from '../pages/buyer/CataloguePage'
import { ProductDetailsPage } from '../pages/buyer/ProductDetailsPage'
import { SellerDashboardPage } from '../pages/seller/SellerDashboardPage'
import { SellerProductsPage } from '../pages/seller/SellerProductsPage'
import { SellerProductFormPage } from '../pages/seller/SellerProductFormPage'
import {
  BuyerOrdersPage,
  SellerOrdersPage,
} from '../features/orders/OrdersPage'
import {
  BuyerOrderDetailsPage,
  SellerOrderDetailsPage,
} from '../features/orders/OrderDetailsPage'
import { NotFoundPage } from '../pages/NotFoundPage'
import { AuthProvider } from '../features/auth/AuthProvider'
import { dashboardPath, useAuth } from '../features/auth/AuthContext'
import { FormNotice } from '../components/ui/FormNotice'
import { Button } from '../components/ui/Button'
import { useLocation, navigate, buyerDestination, authHref } from './navigation'
import { demoEnabled } from '../config/dataMode'
const SellerPreviewPage = lazy(
  () => import('../pages/seller/SellerPreviewPage'),
)

function Routes({ passwordUpdated, setPasswordUpdated }) {
  const auth = useAuth()
  const cart = useCart()
  const location = useLocation()
  const path = location.split(/[?#]/)[0].replace(/\/+$/, '') || '/'
  const [registered, setRegistered] = useState(false)
  const params = new URLSearchParams(location.split('?')[1]?.split('#')[0])
  const returnTo = buyerDestination(
    params.get('next') || window.history.state?.returnTo,
  )
  const productRoute = path === '/products' || /^\/products\/[^/]+$/.test(path)
  const authPage = ['/', '/login', '/register'].includes(path)
  const editProduct = /^\/seller\/products\/([1-9]\d*)\/edit$/.exec(path)
  const sellerProductPage =
    path === '/seller/products' ||
    path === '/seller/products/new' ||
    editProduct
  const buyerOrder = /^\/buyer\/orders(?:\/([1-9]\d*))?$/.exec(path)
  const sellerOrder = /^\/seller\/orders(?:\/([1-9]\d*))?$/.exec(path)
  const confirmation = /^\/buyer\/checkout\/confirmation\/([1-9]\d*)$/.exec(
    path,
  )
  const buyerPage =
    ['/buyer/dashboard', '/buyer/cart', '/buyer/checkout'].includes(path) ||
    confirmation ||
    buyerOrder
  const protectedRole =
    path === '/seller/dashboard' || sellerProductPage || sellerOrder
      ? 'seller'
      : buyerPage || (productRoute && !demoEnabled)
        ? 'buyer'
        : null
  const destination = auth.user
    ? (authPage && auth.user.role === 'buyer' && returnTo) ||
      dashboardPath(auth.user.role)
    : '/login'
  const redirect =
    !auth.loading &&
    !auth.error &&
    ((authPage && auth.user) ||
      (protectedRole && (!auth.user || auth.user.role !== protectedRole)))
  useEffect(() => {
    if (redirect)
      navigate(destination, {
        replace: true,
        state: { returnTo: buyerDestination(location) },
      })
  }, [redirect, destination, location])
  if (
    productRoute &&
    (demoEnabled || (!auth.loading && !auth.error && !redirect))
  )
    return path === '/products' ? (
      <CataloguePage key={auth.user?.id} />
    ) : (
      <ProductDetailsPage
        key={`${auth.user?.id}:${path}`}
        id={path.split('/')[2]}
        onAddToCart={
          cart.enabled
            ? ({ product_id, quantity }) => cart.add(product_id, quantity)
            : undefined
        }
        cartPending={cart.pending}
      />
    )
  if (demoEnabled && path === '/demo/seller/dashboard')
    return (
      <Suspense fallback={<p role="status">Loading frontend demonstration…</p>}>
        <SellerPreviewPage />
      </Suspense>
    )
  if (auth.loading) return <p role="status">Checking your session…</p>
  if (auth.error)
    return (
      <>
        <FormNotice>{auth.error}</FormNotice>
        <Button onClick={auth.retry}>Try again</Button>
        <Button onClick={auth.logout}>Back to login</Button>
      </>
    )
  if (redirect) return <p role="status">Redirecting…</p>
  if (path === '/seller/products')
    return <SellerProductsPage key={auth.user.id} />
  if (sellerProductPage)
    return (
      <SellerProductFormPage
        key={`${auth.user.id}:${path}`}
        productId={editProduct?.[1]}
      />
    )
  if (buyerOrder)
    return buyerOrder[1] ? (
      <BuyerOrderDetailsPage
        key={`${auth.user.id}:${path}`}
        id={buyerOrder[1]}
      />
    ) : (
      <BuyerOrdersPage key={auth.user.id} />
    )
  if (sellerOrder)
    return sellerOrder[1] ? (
      <SellerOrderDetailsPage
        key={`${auth.user.id}:${path}`}
        id={sellerOrder[1]}
      />
    ) : (
      <SellerOrdersPage key={auth.user.id} />
    )
  if (protectedRole === 'seller') return <SellerDashboardPage />
  if (path === '/buyer/cart') return <CartPage />
  if (path === '/buyer/checkout') return <CheckoutPage />
  if (confirmation)
    return (
      <CheckoutConfirmationPage
        key={`${auth.user.id}:${path}`}
        orderId={confirmation[1]}
      />
    )
  if (protectedRole === 'buyer') return <DashboardPage />
  if (path === '/') return <HomePage />
  if (path === '/register')
    return (
      <RegisterPage
        key={params.get('role')}
        initialRole={params.get('role') === 'seller' ? 'seller' : 'buyer'}
        returnTo={returnTo}
        onRegister={async ({ fullName, ...details }) => {
          await auth.register({ name: fullName, ...details })
          setPasswordUpdated(false)
          setRegistered(true)
          navigate(authHref('/login', returnTo), { replace: true })
        }}
      />
    )
  if (path !== '/' && path !== '/login') return <NotFoundPage />
  return (
    <>
      <LoginPage
        passwordUpdated={passwordUpdated}
        registered={registered}
        returnTo={returnTo}
        registrationHref={authHref('/register', returnTo)}
        onLogin={async (credentials) => {
          const user = await auth.login(credentials)
          setPasswordUpdated(false)
          setRegistered(false)
          navigate(
            (user.role === 'buyer' && returnTo) || dashboardPath(user.role),
            { replace: true },
          )
        }}
      />
    </>
  )
}
// Session restoration re-keys the buyer cart. Keep recovery state outside that subtree.
function PublicRoutes() {
  const auth = useAuth()
  const path = useLocation().split(/[?#]/)[0].replace(/\/+$/, '')
  const [passwordUpdated, setPasswordUpdated] = useState(false)
  if (recoveryEnabled && path === '/forgot-password')
    return <ForgotPasswordPage />
  if (recoveryEnabled && path === '/reset-password')
    return (
      <ResetPasswordPage
        onSuccess={() => {
          auth.logout()
          setPasswordUpdated(true)
          navigate('/login', { replace: true })
        }}
      />
    )
  return (
    <CartProvider>
      <Routes
        passwordUpdated={passwordUpdated}
        setPasswordUpdated={setPasswordUpdated}
      />
    </CartProvider>
  )
}

export function App() {
  return (
    <AuthProvider>
      <PublicRoutes />
    </AuthProvider>
  )
}
