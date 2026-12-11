import { ProductImage } from '../catalogue/components/ProductCard'
import { liveCurrency, livePrice } from '../catalogue/apiService'
import { useState } from 'react'
import { Link } from '../../components/Link'
import { Notice } from '../../components/marketplace/States'
import { cartItemIssue, useCart } from './CartContext'

export function CartSummary({ data, editable = false }) {
  return (
    <section className="buyer-cart-summary" aria-label="Cart summary">
      {data.items.map((item) => (
        <CartLine key={item.id} item={item} editable={editable} />
      ))}
      <p className="buyer-cart-total">
        <strong>
          Total ({data.total_quantity}{' '}
          {data.total_quantity === 1 ? 'pack' : 'packs'}) ·{' '}
          {livePrice(data.total_price)}
        </strong>
      </p>
      {!liveCurrency && <small>Listing currency unconfirmed.</small>}
    </section>
  )
}

function CartLine({ item, editable }) {
  const cart = useCart()
  const [draft, setDraft] = useState(null)
  const quantity = draft ?? item.quantity
  const [error, setError] = useState('')
  const { product } = item
  const issue = cartItemIssue(item)

  async function change(action) {
    setError('')
    try {
      await action()
    } catch (failure) {
      setError(failure.fields?.quantity || failure.message)
    }
  }

  return (
    <article className="buyer-cart-line">
      <ProductImage image={{ url: product.image_url }} name={product.name} />
      <div className="buyer-cart-description">
        <h2>
          {product.is_active ? (
            <Link href={`/products/${product.id}`}>{product.name}</Link>
          ) : (
            product.name
          )}
        </h2>
        <p>
          {product.pack_size} · {livePrice(item.unit_price)} per pack
        </p>
        <p>
          {item.quantity} × {livePrice(item.unit_price)} · Subtotal{' '}
          {livePrice(item.subtotal)}
        </p>
      </div>
      {issue && <Notice error>{issue}</Notice>}
      {editable && (
        <>
          <form
            className="purchase-actions flex-wrap"
            onSubmit={async (event) => {
              event.preventDefault()
              await change(async () => {
                await cart.update(item.id, Number(quantity))
                setDraft(null)
              })
            }}
          >
            <label>
              Quantity
              <input
                type="number"
                className="ml-2 w-20"
                required
                min="1"
                step="1"
                max={product.stock_quantity}
                value={quantity}
                disabled={
                  !product.is_active || !product.stock_quantity || cart.pending
                }
                onChange={(event) => setDraft(event.target.value)}
              />
            </label>
            <button
              type="submit"
              className="market-outline"
              disabled={
                !product.is_active || !product.stock_quantity || cart.pending
              }
            >
              Update
            </button>
            <button
              type="button"
              className="market-outline"
              disabled={cart.pending}
              onClick={() => void change(() => cart.remove(item.id))}
            >
              Remove
            </button>
          </form>
          {error && <Notice error>{error}</Notice>}
        </>
      )}
    </article>
  )
}
