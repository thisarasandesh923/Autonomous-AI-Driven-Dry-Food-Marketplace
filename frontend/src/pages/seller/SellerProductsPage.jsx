import { useEffect, useRef, useState } from 'react'
import { Notice, RequestState } from '../../components/marketplace/States'
import { Icon } from '../../components/marketplace/Icon'
import { useAuth } from '../../features/auth/AuthContext'
import { liveCurrency, livePrice } from '../../features/catalogue/apiService'
import { sellerApi } from '../../features/seller/api'
import { useSellerProducts } from '../../features/seller/useSellerProducts'
import { SellerLayout } from '../../layouts/SellerLayout'

function ProductImage({ url }) {
  const [failed, setFailed] = useState(false)
  return url && /^https?:\/\//i.test(url) && !failed ? (
    <img
      src={url}
      alt=""
      width="80"
      height="80"
      loading="lazy"
      referrerPolicy="no-referrer"
      onError={() => setFailed(true)}
    />
  ) : (
    <div className="seller-product-placeholder" aria-hidden="true">
      <Icon name="shop" />
    </div>
  )
}

export function SellerProductsPage() {
  const { user, request } = useAuth()
  const resource = useSellerProducts(user.id, request)
  const [updates, setUpdates] = useState({})
  const [pending, setPending] = useState({})
  const [errors, setErrors] = useState({})
  const requests = useRef(new Map())
  const [notice] = useState(() => {
    const action = window.history.state?.sellerProductSaved
    return action === 'created'
      ? 'Product added.'
      : action === 'updated'
        ? 'Product updated.'
        : ''
  })
  useEffect(() => {
    const active = requests.current
    return () => {
      for (const controller of active.values()) controller.abort()
      active.clear()
    }
  }, [])

  async function toggleAvailability(product) {
    const { id, is_active: active, name } = product
    if (
      requests.current.has(id) ||
      (active && !window.confirm(`Deactivate ${name}?`))
    )
      return
    const controller = new AbortController()
    requests.current.set(id, controller)
    setPending((previous) => ({ ...previous, [id]: true }))
    setErrors((previous) => ({ ...previous, [id]: '' }))
    try {
      const saved = await sellerApi.availability(
        request,
        id,
        !active,
        controller.signal,
      )
      if (!controller.signal.aborted)
        setUpdates((previous) => ({ ...previous, [id]: saved }))
    } catch (error) {
      if (!controller.signal.aborted)
        setErrors((previous) => ({ ...previous, [id]: error.message }))
    } finally {
      if (!controller.signal.aborted) {
        requests.current.delete(id)
        setPending((previous) => ({ ...previous, [id]: false }))
      }
    }
  }

  return (
    <SellerLayout user={user}>
      <title>My Products · Ceylon Pantry</title>
      <header className="seller-title seller-product-heading">
        <div>
          <h1>My Products</h1>
          {resource.data && (
            <p>
              {resource.data.total}{' '}
              {resource.data.total === 1 ? 'product' : 'products'}
            </p>
          )}
        </div>
        <a className="market-primary" href="/seller/products/new">
          Add Product
        </a>
      </header>
      {notice && <Notice>{notice}</Notice>}
      <RequestState {...resource}>
        {resource.data?.items.length === 0 && (
          <Notice>
            No products yet. Add a product to start your inventory.
          </Notice>
        )}
        {resource.data?.items.length > 0 && (
          <ul className="seller-product-list">
            {resource.data.items.map((item) => {
              const product = updates[item.id] || item
              return (
                <li
                  key={product.id}
                  className="market-panel seller-product-card"
                >
                  <ProductImage
                    key={product.image_url}
                    url={product.image_url}
                  />
                  <div className="seller-product-info">
                    <h2>{product.name}</h2>
                    <p>
                      {product.category} · {product.pack_size} ·{' '}
                      {product.origin}
                    </p>
                    <p>
                      Price {livePrice(product.price)}
                      {!liveCurrency && ' · currency not configured'}
                    </p>
                    <p>
                      Stock: {product.stock_quantity}
                      {product.stock_quantity === 0 && ' · Out of stock'}
                    </p>
                    <p aria-live="polite">
                      <strong>
                        {product.is_active ? 'Active' : 'Inactive'}
                      </strong>
                    </p>
                    {errors[product.id] && (
                      <Notice error>{errors[product.id]}</Notice>
                    )}
                  </div>
                  <div className="seller-product-actions">
                    <a
                      className="market-outline"
                      aria-label={`Edit ${product.name}`}
                      href={`/seller/products/${product.id}/edit`}
                    >
                      Edit
                    </a>
                    <button
                      className="market-outline"
                      type="button"
                      disabled={pending[product.id]}
                      aria-label={
                        pending[product.id]
                          ? `Updating ${product.name}`
                          : `${product.is_active ? 'Deactivate' : 'Activate'} ${product.name}`
                      }
                      onClick={() => toggleAvailability(product)}
                    >
                      {pending[product.id]
                        ? 'Updating…'
                        : product.is_active
                          ? 'Deactivate'
                          : 'Activate'}
                    </button>
                  </div>
                </li>
              )
            })}
          </ul>
        )}
      </RequestState>
    </SellerLayout>
  )
}
