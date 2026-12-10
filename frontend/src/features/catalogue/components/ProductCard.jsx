import { Link } from '../../../components/Link'
import { Icon } from '../../../components/marketplace/Icon'
import { UnavailableButton } from '../../../components/marketplace/States'
import { catalogueOrigin } from '../../../app/navigation'
import { money } from '../api'
import { livePrice } from '../apiService'
import { demoEnabled } from '../../../config/dataMode'
import { useState } from 'react'
export function ProductImage({ image, name, className = '' }) {
  const [failedUrl, setFailedUrl] = useState(null)
  return image?.url && image.url !== failedUrl ? (
    <img
      className={`product-photo ${className}`}
      src={image.url}
      alt={image.alt || name}
      loading="lazy"
      onError={() => setFailedUrl(image.url)}
    />
  ) : (
    <div
      className={`product-placeholder ${className}`}
      role="img"
      aria-label={`${name} — photograph not available`}
    >
      <Icon name="leaf" size={40} />
      <span>Product photograph coming soon</span>
    </div>
  )
}
export function ProductCard({ product }) {
  const variant =
    demoEnabled &&
    (product.display_variant ||
      product.variants.find((item) => item.stock > 0) ||
      product.variants[0])
  return (
    <article className="product-card">
      <div className="product-media">
        <Link
          href={`/products/${product.id}`}
          state={() => ({ catalogue: catalogueOrigin() })}
        >
          <ProductImage image={product.images[0]} name={product.name} />
        </Link>
        {demoEnabled && product.destinations.includes('GB') && (
          <span className="market-badge green">UK eligible</span>
        )}
        <UnavailableButton
          className="wishlist"
          label={`Save ${product.name} — wishlist is not available yet`}
        >
          <Icon name="heart" size={16} />
        </UnavailableButton>
      </div>
      <p className="product-byline">
        {demoEnabled ? product.origin : product.category} ·{' '}
        {product.seller?.name || `Seller #${product.seller_id}`}
      </p>
      <h3>
        <Link
          href={`/products/${product.id}`}
          state={() => ({ catalogue: catalogueOrigin() })}
        >
          {product.name}
        </Link>
      </h3>
      <div className="product-price">
        <p>
          {!demoEnabled ? (
            <>
              <strong>{livePrice(product.price)}</strong>
              <span> / {product.pack_size}</span>
            </>
          ) : variant ? (
            <>
              <strong>{money(variant.price_minor, product.currency)}</strong>
              <span> / {variant.pack}</span>
            </>
          ) : (
            'Price unavailable'
          )}
        </p>
        <Link
          className="product-plus"
          href={`/products/${product.id}`}
          state={() => ({ catalogue: catalogueOrigin() })}
          aria-label={`Choose ${product.name}`}
        >
          +
        </Link>
      </div>
      <p className="product-stock">
        {demoEnabled ? (
          <>
            {product.variants.some((v) => v.stock > 0)
              ? 'In stock'
              : 'Out of stock'}{' '}
            · Shipping calculated by seller
          </>
        ) : product.stock_quantity > 0 ? (
          `In stock · ${product.stock_quantity} packs`
        ) : (
          'Out of stock · 0 packs'
        )}
      </p>
      {product.is_demo && (
        <small className="demo-label">Illustrative demo product</small>
      )}
    </article>
  )
}
