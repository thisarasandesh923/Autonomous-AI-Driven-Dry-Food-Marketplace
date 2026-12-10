import { Notice } from '../../components/marketplace/States'
import { BuyerLayout } from '../../layouts/BuyerLayout'
import { SellerLayout } from '../../layouts/SellerLayout'
import { useAuth } from '../auth/AuthContext'
import './orders.css'

export function OrderLayout({ seller, children }) {
  const { user } = useAuth()
  const content = <section className="orders-panel">{children}</section>
  return seller ? (
    <SellerLayout user={user}>{content}</SellerLayout>
  ) : (
    <BuyerLayout>{content}</BuyerLayout>
  )
}

export function OrderState({ resource, children }) {
  if (resource.error)
    return (
      <Notice error>
        {resource.error.message}{' '}
        <button
          type="button"
          className="market-outline"
          onClick={resource.retry}
        >
          Try again
        </button>
      </Notice>
    )
  if (resource.loading) return <Notice>Loading orders…</Notice>
  return children(resource.data)
}

export function Amount({ value, currency }) {
  return new Intl.NumberFormat(undefined, {
    style: 'currency',
    currency,
    currencyDisplay: 'code',
  }).format(value)
}

export function OrderDate({ value }) {
  return <time dateTime={value}>{new Date(value).toLocaleDateString()}</time>
}

export function DeliveryAddress({ delivery }) {
  return (
    <section>
      <h2>Delivery address</h2>
      <address>
        {delivery.recipient_name}
        <br />
        {delivery.address_line_1}
        <br />
        {delivery.address_line_2 && (
          <>
            {delivery.address_line_2}
            <br />
          </>
        )}
        {delivery.city} {delivery.postal_code}
        <br />
        {delivery.country}
        <br />
        {delivery.phone}
      </address>
    </section>
  )
}

export function OrderItems({ items, currency }) {
  return (
    <ul className="order-items" aria-label="Purchased products">
      {items.map((item) => (
        <li key={item.id}>
          <strong>{item.product_name}</strong>
          <span>
            {item.pack_size} · {item.quantity} ×{' '}
            <Amount value={item.unit_price} currency={currency} />
          </span>
          <Amount value={item.subtotal} currency={currency} />
        </li>
      ))}
    </ul>
  )
}
