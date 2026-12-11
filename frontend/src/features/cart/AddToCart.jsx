import { catalogueOrigin } from '../../app/navigation'
import { useState } from 'react'
import { Link } from '../../components/Link'
import { Notice } from '../../components/marketplace/States'

export function AddToCart({
  productId,
  quantity,
  available,
  pending,
  onAddToCart,
}) {
  const [feedback, setFeedback] = useState(null)

  async function add() {
    setFeedback(null)
    try {
      await onAddToCart({ product_id: productId, quantity })
      setFeedback({ text: 'Added to your cart.' })
    } catch (error) {
      setFeedback({
        error: true,
        text:
          error.fields?.quantity || error.fields?.product_id || error.message,
      })
    }
  }

  return (
    <div>
      <button
        type="button"
        className="market-primary"
        disabled={!available || pending || !onAddToCart}
        onClick={add}
      >
        {pending ? 'Adding to cart…' : 'Add to cart'}
      </button>
      {feedback && (
        <Notice error={feedback.error}>
          {feedback.text}{' '}
          {!feedback.error && (
            <span className="buyer-actions">
              <Link className="buyer-link" href="/buyer/cart">
                View cart
              </Link>
              <Link className="buyer-link" href={catalogueOrigin().url}>
                Continue shopping
              </Link>
            </span>
          )}
        </Notice>
      )}
    </div>
  )
}
