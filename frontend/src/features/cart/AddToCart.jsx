import { useState } from 'react'
import { Link } from '../../components/Link'
import { Notice, UnavailableButton } from '../../components/marketplace/States'
import { useAuth } from '../auth/AuthContext'
import { useCart } from './CartContext'

export function AddToCart({ productId, quantity, available, children }) {
  const { user, loading } = useAuth()
  const cart = useCart()
  const [feedback, setFeedback] = useState(null)

  if (!loading && !user && available)
    return (
      <Link className="market-primary" href="/login">
        Log in to add to cart
      </Link>
    )
  if (!cart?.enabled || !available)
    return (
      <UnavailableButton className="market-primary">
        {children}
      </UnavailableButton>
    )

  async function add() {
    setFeedback(null)
    try {
      await cart.add(productId, quantity)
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
        disabled={cart.pending}
        onClick={add}
      >
        {children}
      </button>
      {feedback && (
        <Notice error={feedback.error}>
          {feedback.text}{' '}
          {!feedback.error && <Link href="/buyer/cart">View cart</Link>}
        </Notice>
      )}
    </div>
  )
}
