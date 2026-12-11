import { useState } from 'react'
import { AddToCart } from '../../cart/AddToCart'
import { money } from '../api'
import { UnavailableButton } from '../../../components/marketplace/States'
import { Icon } from '../../../components/marketplace/Icon'
import { demoEnabled } from '../../../config/dataMode'
import { liveCurrency, livePrice } from '../apiService'

export function ProductPurchasePanel({
  product,
  onAddToCart,
  cartPending = false,
}) {
  return demoEnabled ? (
    <DemoPurchasePanel product={product} />
  ) : (
    <LivePurchasePanel
      product={product}
      onAddToCart={onAddToCart}
      cartPending={cartPending}
    />
  )
}

function QuantitySelector({ quantity, max, setQuantity, disabled = false }) {
  return (
    <div className="quantity">
      <button
        aria-label="Decrease quantity"
        disabled={disabled || quantity <= 1}
        onClick={() => setQuantity(quantity - 1)}
      >
        −
      </button>
      <output aria-label="Quantity">{quantity}</output>
      <button
        aria-label="Increase quantity"
        disabled={disabled || quantity >= max}
        onClick={() => setQuantity(quantity + 1)}
      >
        +
      </button>
    </div>
  )
}

function LivePurchasePanel({ product, onAddToCart, cartPending }) {
  const [selected, setSelected] = useState(1)
  const stock = product.is_active ? product.stock_quantity : 0
  const quantity = Math.min(selected, stock)
  return (
    <>
      <div className="filter-chips">
        <span className="market-badge">
          {!product.is_active
            ? 'Unavailable'
            : stock
              ? `In stock · ${stock} packs`
              : 'Out of stock · 0 packs'}
        </span>
      </div>
      <p className="product-seller-label">
        {product.seller.name} · {product.origin}
      </p>
      <h1>{product.name}</h1>
      <p className="product-description">{product.description}</p>
      <p className="detail-price">
        {livePrice(product.price)} <span>/ {product.pack_size}</span>
      </p>
      {!liveCurrency && <small>Listing currency unconfirmed.</small>}
      <div className="purchase-actions">
        <QuantitySelector
          quantity={quantity}
          max={stock}
          setQuantity={setSelected}
          disabled={cartPending}
        />
        <AddToCart
          productId={product.id}
          quantity={quantity}
          onAddToCart={onAddToCart}
          available={quantity > 0}
          pending={cartPending}
        />
      </div>
      {!onAddToCart && (
        <p className="market-muted purchase-note">
          Adding to cart is currently unavailable.
        </p>
      )}
    </>
  )
}

function DemoPurchasePanel({ product }) {
  const [variantId, setVariantId] = useState(
    product.variants.find((v) => v.stock > 0)?.id || product.variants[0]?.id,
  )
  const [quantity, setQuantity] = useState(1)
  const variant = product.variants.find((v) => v.id === variantId)
  const eligible = product.destinations.includes('GB')
  return (
    <>
      <div className="filter-chips">
        <span className={`market-badge ${eligible ? 'green' : ''}`}>
          {eligible ? 'UK eligible' : 'Not eligible for UK'}
        </span>
        <span className="market-badge">
          {variant?.stock
            ? `In stock · ${variant.stock} packs`
            : 'Out of stock'}
        </span>
        {product.is_demo && (
          <span className="market-badge">Illustrative demo</span>
        )}
      </div>
      <p className="product-seller-label">
        {product.seller.name} · {product.origin}
      </p>
      <h1>{product.name}</h1>
      <p className="product-description">{product.description}</p>
      <p className="detail-price">
        {variant
          ? money(variant.price_minor, product.currency)
          : 'Price unavailable'}{' '}
        <span>
          {product.currency} / {variant?.pack}
        </span>
      </p>
      <div className="purchase-options">
        <span>Pack size</span>
        {product.variants.map((v) => (
          <button
            className={`variant ${v.id === variantId ? 'selected' : ''}`}
            key={v.id}
            aria-pressed={v.id === variantId}
            onClick={() => {
              setVariantId(v.id)
              setQuantity(1)
            }}
          >
            {v.pack} · {money(v.price_minor, product.currency)}
          </button>
        ))}
      </div>
      <div className="purchase-actions">
        <QuantitySelector
          quantity={quantity}
          max={eligible ? variant?.stock || 0 : 0}
          setQuantity={setQuantity}
        />
        <UnavailableButton className="market-primary">
          Add {quantity} to cart ·{' '}
          {money((variant?.price_minor || 0) * quantity, product.currency)}
        </UnavailableButton>
        <UnavailableButton
          className="market-outline"
          label="Wishlist is not available yet"
        >
          <Icon name="heart" />
        </UnavailableButton>
      </div>
      <p className="market-muted purchase-note">
        Cart and wishlist are not available in this phase. No items will be
        saved.
      </p>
      <div className="shipping-panel">
        <strong>
          {eligible
            ? 'Available for United Kingdom'
            : 'Unavailable for United Kingdom'}
        </strong>
        <p>
          {product.shipping || 'Shipping estimates have not been provided.'}
        </p>
      </div>
      <p className="market-muted purchase-note">
        Approved listing · {product.active ? 'Active' : 'Inactive'}. Destination
        eligibility is a marketplace setting, not a customs certification.
      </p>
    </>
  )
}
