import { useCallback, useEffect, useState, useRef } from 'react'
import { BuyerLayout } from '../../layouts/BuyerLayout'
import { useLocation, navigate } from '../../app/navigation'
import { catalogueApi } from '../../features/catalogue/api'
import { useResource } from '../../api/useResource'
import { ProductCard } from '../../features/catalogue/components/ProductCard'
import {
  CatalogueFilters,
  LiveCatalogueFilters,
} from '../../features/catalogue/components/CatalogueFilters'
import { useAuth } from '../../features/auth/AuthContext'
import { demoEnabled } from '../../config/dataMode'
import { liveCurrency } from '../../features/catalogue/apiService'
import { Notice, RequestState } from '../../components/marketplace/States'

function useCatalogue(query) {
  const { get } = useAuth()
  const fetcher = useCallback(
    (signal) => catalogueApi.list(query, signal, get),
    [query, get],
  )
  return useResource(query, fetcher)
}

export function CataloguePage() {
  const [filtersOpen, setFiltersOpen] = useState(false)
  const filtersButton = useRef(null)
  const location = useLocation()
  const query = new URL(location, window.location.origin).search.slice(1)
  const params = new URLSearchParams(query)
  const searchKey = demoEnabled ? 'q' : 'search'
  const searchLabel = demoEnabled
    ? 'Search foods, ingredients or sellers'
    : 'Search product names and descriptions'
  const filterLabels = {
    search: 'Search',
    category: 'Category',
    in_stock: 'Availability',
    min_price: 'Minimum price',
    max_price: 'Maximum price',
    seller_id: 'Seller',
  }
  const appliedFilters = Object.entries(filterLabels).filter(([key]) =>
    params.has(key),
  )
  const resource = useCatalogue(query)
  useEffect(() => {
    if (!resource.data) return
    const frame = requestAnimationFrame(() =>
      window.scrollTo(0, window.history.state?.scroll || 0),
    )
    return () => cancelAnimationFrame(frame)
  }, [resource.data])
  function update(key, values) {
    const next = new URLSearchParams(query)
    next.delete(key)
    values.forEach((value) => next.append(key, value))
    if (key !== 'page') next.delete('page')
    navigate(`/products?${next}`, { state: { scroll: window.scrollY } })
  }
  function applyFilters(values) {
    if (filtersOpen) {
      setFiltersOpen(false)
      filtersButton.current?.focus()
    }
    const next = new URLSearchParams(query)
    next.delete('page')
    for (const [key, input] of values) {
      const value = input.trim()
      if (value) next.set(key, value)
      else next.delete(key)
    }
    navigate(`/products?${next}`, { state: { scroll: window.scrollY } })
  }
  const reset = () =>
    navigate('/products', { state: { scroll: window.scrollY } })
  return (
    <BuyerLayout>
      <title>Shop pantry · DryLeaf</title>

      <div className="catalogue-heading">
        <div>
          <h1>The island pantry.</h1>
          <p>Explore dry foods by category, price and pack availability.</p>
        </div>
        {demoEnabled && <span className="market-badge">United Kingdom</span>}
      </div>
      <form
        className="catalogue-search"
        key={query}
        role="search"
        onSubmit={(e) => {
          e.preventDefault()
          update(
            searchKey,
            [new FormData(e.currentTarget).get(searchKey).trim()].filter(
              Boolean,
            ),
          )
        }}
      >
        <label className="sr-only" htmlFor="catalogue-search">
          {searchLabel}
        </label>
        <span aria-hidden="true">⌕</span>
        <input
          id="catalogue-search"
          name={searchKey}
          maxLength={demoEnabled ? undefined : 200}
          defaultValue={params.get(searchKey) || ''}
          placeholder={searchLabel}
        />
        <button className="market-primary">Search</button>
      </form>
      <Notice>
        {demoEnabled
          ? 'Approved, active products eligible for United Kingdom. All prices in USD. Shipping is calculated per seller.'
          : liveCurrency
            ? 'Prices in USD.'
            : 'Prices are shown as entered by sellers. Currency has not been confirmed.'}
      </Notice>
      {resource.error && (
        <button
          className="market-outline"
          onClick={() => navigate('/products')}
        >
          Reset filters
        </button>
      )}
      <RequestState {...resource} loading={resource.loading && !resource.data}>
        <div className="catalogue-body">
          {resource.data && (
            <>
              <div className="buyer-filter-column">
                <button
                  ref={filtersButton}
                  className="filter-toggle market-outline"
                  aria-expanded={filtersOpen}
                  aria-controls="pantry-filters"
                  onClick={() => setFiltersOpen(!filtersOpen)}
                >
                  Filters
                </button>
                <div id="pantry-filters" data-open={filtersOpen}>
                  {demoEnabled ? (
                    <CatalogueFilters
                      facets={resource.data.facets}
                      params={params}
                      update={update}
                      reset={reset}
                    />
                  ) : (
                    <LiveCatalogueFilters
                      key={query}
                      params={params}
                      apply={applyFilters}
                      reset={reset}
                    />
                  )}
                </div>
              </div>
              <section
                className="min-w-0 wrap-anywhere"
                aria-label="Product results"
              >
                <div className="catalogue-toolbar" aria-busy={resource.loading}>
                  <p aria-live="polite">
                    {resource.data.total}{' '}
                    {resource.data.total === 1 ? 'product' : 'products'} ·{' '}
                    {params.getAll('category').join(', ') || 'All foods'}
                  </p>
                  <label>
                    Sort:{' '}
                    <select
                      value={
                        params.get('sort') ||
                        (demoEnabled ? 'featured' : 'newest')
                      }
                      onChange={(e) => update('sort', [e.target.value])}
                    >
                      {demoEnabled ? (
                        <option value="featured">Featured</option>
                      ) : (
                        <option value="newest">Newest</option>
                      )}
                      <option value="price_asc">Price: low to high</option>
                      <option value="price_desc">Price: high to low</option>
                      {demoEnabled ? (
                        <option value="name">Name</option>
                      ) : (
                        <>
                          <option value="name_asc">Name: A to Z</option>
                          <option value="name_desc">Name: Z to A</option>
                        </>
                      )}
                    </select>
                  </label>
                </div>
                {!demoEnabled && appliedFilters.length > 0 && (
                  <div className="filter-chips" aria-label="Applied filters">
                    {appliedFilters.map(([key, label]) => {
                      const value = params.get(key)
                      const text =
                        key === 'seller_id'
                          ? 'Selected seller'
                          : key === 'in_stock'
                            ? value === 'true'
                              ? 'In stock'
                              : 'Out of stock'
                            : label + ' · ' + value
                      return (
                        <button
                          key={key}
                          className="market-badge"
                          aria-label={'Remove filter: ' + text}
                          onClick={() => update(key, [])}
                        >
                          {text} ×
                        </button>
                      )
                    })}
                    <button className="buyer-link" onClick={reset}>
                      Clear filters
                    </button>
                  </div>
                )}
                {demoEnabled && (
                  <div className="filter-chips">
                    <span className="market-badge">United Kingdom</span>
                    {params.get('in_stock') !== 'false' && (
                      <button
                        className="market-badge"
                        onClick={() => update('in_stock', ['false'])}
                      >
                        In stock ×
                      </button>
                    )}
                    {[
                      'q',
                      'category',
                      'seller',
                      'min_price',
                      'max_price',
                    ].flatMap((key) =>
                      params.getAll(key).map((value) => (
                        <button
                          className="market-badge"
                          key={`${key}:${value}`}
                          onClick={() =>
                            update(
                              key,
                              params.getAll(key).filter((v) => v !== value),
                            )
                          }
                        >
                          {key === 'seller'
                            ? resource.data.facets.sellers.find(
                                (s) => String(s.id) === value,
                              )?.name || value
                            : value}{' '}
                          ×
                        </button>
                      )),
                    )}
                    <small>Destination eligibility applied</small>
                  </div>
                )}
                {resource.loading ? (
                  <Notice>Loading pantry data…</Notice>
                ) : !resource.data.items.length ? (
                  <Notice>
                    No foods match your selection. Try another search or reset
                    the filters.
                  </Notice>
                ) : (
                  <div className="product-grid">
                    {resource.data.items.map((product) => (
                      <ProductCard key={product.id} product={product} />
                    ))}
                  </div>
                )}
                {!resource.loading && (
                  <div className="catalogue-pagination">
                    {resource.data.page > 1 && (
                      <button
                        className="market-outline"
                        onClick={() =>
                          update('page', [String(resource.data.page - 1)])
                        }
                      >
                        Previous
                      </button>
                    )}
                    <span>
                      {resource.data.total
                        ? `Page ${resource.data.page} of ${resource.data.pages}`
                        : 'No results'}
                    </span>
                    {resource.data.page < resource.data.pages && (
                      <button
                        className="market-outline"
                        onClick={() =>
                          update('page', [String(resource.data.page + 1)])
                        }
                      >
                        Next
                      </button>
                    )}
                  </div>
                )}
              </section>
            </>
          )}
        </div>
      </RequestState>
    </BuyerLayout>
  )
}
