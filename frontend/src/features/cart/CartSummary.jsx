import { useState } from 'react'
import { Link } from '../../components/Link'
import { Notice } from '../../components/marketplace/States'
import { cartItemIssue, cartMoney, useCart } from './CartContext'

export function CartSummary({ data, editable = false }) {
  return (
    <section aria-label="Cart summary">
      {data.items.map((item) => (
        <CartLine
          key={`${item.id}:${item.quantity}`}
          item={item}
          editable={editable}
        />
      ))}
      <p>
        <strong>
          Total ({data.total_quantity} packs) ·{' '}
          {cartMoney.format(data.total_price)}
        </strong>
      </p>
    </section>
  )
}

function CartLine({ item, editable }) {
  const cart = useCart()
  const [quantity, setQuantity] = useState(item.quantity)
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
    <article className="market-panel mb-4">
      {product.image_url ? (
        <img src={product.image_url} alt="" width="72" height="72" />
      ) : (
        <span className="market-muted">Image unavailable</span>
      )}
      <h2>
        <Link href={`/products/${product.id}`}>{product.name}</Link>
      </h2>
      <p>
        {product.pack_size} · {cartMoney.format(item.unit_price)} per pack
      </p>
      <p>
        {item.quantity} × {cartMoney.format(item.unit_price)} · Subtotal{' '}
        {cartMoney.format(item.subtotal)}
      </p>
      {issue && <Notice error>{issue}</Notice>}
      {editable && (
        <>
          <form
            className="purchase-actions flex-wrap"
            onSubmit={(event) => {
              event.preventDefault()
              void change(() => cart.update(item.id, Number(quantity)))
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
                onChange={(event) => setQuantity(event.target.value)}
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
