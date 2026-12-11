import { useEffect, useRef, useState } from 'react'
import { Notice, RequestState } from '../../components/marketplace/States'
import { ProductImage } from '../../features/catalogue/components/ProductCard'
import { useAuth } from '../../features/auth/AuthContext'
import { liveCurrency, livePrice } from '../../features/catalogue/apiService'
import { sellerApi } from '../../features/seller/api'
import { useSellerProducts } from '../../features/seller/useSellerProducts'
import { SellerLayout } from '../../layouts/SellerLayout'

export function SellerProductsPage() {
  const { user, request } = useAuth()
  const resource = useSellerProducts(user.id, request)
  const [search, setSearch] = useState('')
  const [filter, setFilter] = useState('all')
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
      (active &&
        !window.confirm(
          `Deactivate ${name}? Buyers will no longer see this listing.`,
        ))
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

  const products = (resource.data?.items || []).map(
    (item) => updates[item.id] || item,
  )
  const visible = products.filter(
    (p) =>
      [p.name, p.category, p.origin].some((value) =>
        value?.toLowerCase().includes(search.trim().toLowerCase()),
      ) &&
      (filter === 'all' ||
        (filter === 'active' && p.is_active) ||
        (filter === 'inactive' && !p.is_active) ||
        (filter === 'empty' && p.stock_quantity === 0)),
  )
  return (
    <SellerLayout user={user}>
      <title>My Products · DryLeaf</title>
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
        {products.length > 0 && (
          <div className="sc-tools">
            <label>
              Search listings
              <input
                type="search"
                value={search}
                placeholder="Name, category or origin"
                onChange={(e) => setSearch(e.target.value)}
              />
            </label>
            <label>
              Show listings
              <select
                value={filter}
                onChange={(e) => setFilter(e.target.value)}
              >
                <option value="all">All products</option>
                <option value="active">Active listings</option>
                <option value="inactive">Inactive listings</option>
                <option value="empty">Out of stock</option>
              </select>
            </label>
            <button
              className="market-outline"
              onClick={() => {
                setSearch('')
                setFilter('all')
              }}
            >
              Reset filters
            </button>
            <p role="status">
              {visible.length} of {products.length} shown
            </p>
          </div>
        )}
        {products.length > 0 && !visible.length && (
          <Notice>
            No listings match these filters. Clear the filters to see your
            inventory.
          </Notice>
        )}
        {visible.length > 0 && (
          <ul className="seller-product-list">
            {visible.map((product) => {
              return (
                <li
                  key={product.id}
                  className="market-panel seller-product-card"
                >
                  <ProductImage
                    image={{ url: product.image_url }}
                    name={product.name}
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
                      <strong className="sc-status">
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
