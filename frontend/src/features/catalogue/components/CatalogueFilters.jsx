import { money } from '../api'
import { liveCurrency } from '../apiService'

export function LiveCatalogueFilters({ params, apply, reset }) {
  const fieldClass = 'w-full rounded border border-border bg-surface p-1.5'
  function submit(event) {
    event.preventDefault()
    const form = event.currentTarget
    const values = new FormData(form)
    const min = values.get('min_price')
    const max = values.get('max_price')
    if (min && max && Number(min) > Number(max)) {
      form.elements.max_price.setCustomValidity(
        'Maximum price must be at least the minimum.',
      )
      form.reportValidity()
      return
    }
    apply(values)
  }
  return (
    <aside className="catalogue-filters" aria-label="Product filters">
      <div className="filter-heading">
        <h2>Filters</h2>
        <button onClick={reset}>Reset all</button>
      </div>
      <form
        className="[&_fieldset>label]:flex-col [&_fieldset>label]:items-start"
        onSubmit={submit}
        onInput={(e) =>
          e.currentTarget.elements.max_price.setCustomValidity('')
        }
      >
        <fieldset>
          <legend>Category</legend>
          <label>
            Category name
            <input
              name="category"
              className={fieldClass}
              maxLength={100}
              defaultValue={params.get('category') || ''}
            />
          </label>
        </fieldset>
        <fieldset>
          <legend>Price{liveCurrency && ` / ${liveCurrency}`}</legend>
          <div className="price-inputs">
            {[
              ['min_price', 'Minimum'],
              ['max_price', 'Maximum'],
            ].map(([name, label]) => (
              <label key={name}>
                {label}
                <input
                  type="number"
                  name={name}
                  min="0"
                  max="9999999999.99"
                  step="0.01"
                  defaultValue={params.get(name) || ''}
                />
              </label>
            ))}
          </div>
        </fieldset>
        <fieldset>
          <legend>Seller</legend>
          <label>
            Seller ID
            <input
              name="seller_id"
              className={fieldClass}
              type="number"
              min="1"
              step="1"
              defaultValue={params.get('seller_id') || ''}
            />
          </label>
        </fieldset>
        <fieldset>
          <legend>Availability</legend>
          <label>
            Stock
            <select
              className={fieldClass}
              name="in_stock"
              defaultValue={params.get('in_stock') || ''}
            >
              <option value="">All stock levels</option>
              <option value="true">In stock</option>
              <option value="false">Out of stock</option>
            </select>
          </label>
        </fieldset>
        <button className="market-outline">Apply filters</button>
      </form>
    </aside>
  )
}
export function CatalogueFilters({ facets, params, update, reset }) {
  function check(key, value, selected) {
    const values = params.getAll(key).filter((item) => item !== String(value))
    if (selected) values.push(String(value))
    update(key, values)
  }
  return (
    <aside className="catalogue-filters" aria-label="Product filters">
      <div className="filter-heading">
        <h2>Filters</h2>
        <button onClick={reset}>Reset all</button>
      </div>
      <fieldset>
        <legend>Category</legend>
        <label>
          <input
            type="checkbox"
            checked={!params.has('category')}
            onChange={() => update('category', [])}
          />
          All foods <span>{facets.eligible_count}</span>
        </label>
        {facets.categories.map((c) => (
          <label key={c.value}>
            <input
              type="checkbox"
              checked={params.getAll('category').includes(c.value)}
              onChange={(e) => check('category', c.value, e.target.checked)}
            />
            {c.value}
            <span>{c.count}</span>
          </label>
        ))}
      </fieldset>
      <fieldset>
        <legend>Price / USD</legend>
        <div className="price-track" />
        <div className="price-inputs">
          <label>
            Minimum
            <input
              type="number"
              min="0"
              step="0.01"
              placeholder={(facets.min_price / 100).toFixed(2)}
              value={
                params.has('min_price')
                  ? Number(params.get('min_price')) / 100
                  : ''
              }
              onChange={(e) =>
                update(
                  'min_price',
                  e.target.value === ''
                    ? []
                    : [String(Math.round(Number(e.target.value) * 100))],
                )
              }
            />
          </label>
          <label>
            Maximum
            <input
              type="number"
              min="0"
              step="0.01"
              placeholder={(facets.max_price / 100).toFixed(2)}
              value={
                params.has('max_price')
                  ? Number(params.get('max_price')) / 100
                  : ''
              }
              onChange={(e) =>
                update(
                  'max_price',
                  e.target.value === ''
                    ? []
                    : [String(Math.round(Number(e.target.value) * 100))],
                )
              }
            />
          </label>
        </div>
        <small>
          {money(facets.min_price)} – {money(facets.max_price)}
        </small>
      </fieldset>
      <fieldset>
        <legend>Seller</legend>
        {facets.sellers.map((s) => (
          <label key={s.id}>
            <input
              type="checkbox"
              checked={params.getAll('seller').includes(String(s.id))}
              onChange={(e) => check('seller', s.id, e.target.checked)}
            />
            {s.name}
            <span>{s.count}</span>
          </label>
        ))}
      </fieldset>
      <fieldset>
        <legend>Availability</legend>
        <label>
          <input
            type="checkbox"
            checked={params.get('in_stock') !== 'false'}
            onChange={(e) => update('in_stock', [String(e.target.checked)])}
          />
          In stock <span>{facets.in_stock_count}</span>
        </label>
        <label>
          <input type="checkbox" checked disabled />
          UK eligible <span>{facets.eligible_count}</span>
        </label>
        <small>Destination eligibility always applies.</small>
      </fieldset>
      <div className="companion">
        <h3>Not sure where to start?</h3>
        <p>
          Pantry comparisons using seller-provided details will be available in
          a future phase.
        </p>
        <button className="market-outline" disabled>
          Ask the pantry ✧
        </button>
      </div>
    </aside>
  )
}
