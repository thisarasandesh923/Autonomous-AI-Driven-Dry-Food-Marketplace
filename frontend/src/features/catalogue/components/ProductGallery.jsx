import { useState } from 'react'
import { productImages } from '../apiService'
import { ProductImage } from './ProductCard'
export function ProductGallery({ product }) {
  const [selected, setSelected] = useState(0)
  const availableImages = productImages(product)
  const images = availableImages.length ? availableImages : [null]
  const activeIndex = Math.min(selected, images.length - 1)
  return (
    <div className="detail-gallery">
      <ProductImage image={images[activeIndex]} name={product.name} />
      <div className="gallery-thumbnails">
        {images.map((image, index) => (
          <button
            key={image?.url || index}
            className={activeIndex === index ? 'selected' : ''}
            onClick={() => setSelected(index)}
            aria-label={`View product image ${index + 1}`}
            aria-pressed={activeIndex === index}
          >
            <ProductImage image={image} name={product.name} />
          </button>
        ))}
        <small>
          Seller pack details are listed below. Photographs may be unavailable.
        </small>
      </div>
    </div>
  )
}
