// Only label stored amounts on installations whose denomination has been verified.
export const liveCurrency =
  import.meta.env.VITE_MARKETPLACE_CURRENCY === 'USD' ? 'USD' : ''

export function livePrice(amount) {
  return liveCurrency ? `${amount} ${liveCurrency}` : String(amount)
}

export function productImages(product) {
  const images = Array.isArray(product.images)
    ? product.images.filter((image) => image?.url)
    : []
  if (images.length) return images
  return product.image_url
    ? [{ url: product.image_url, alt: product.name }]
    : []
}

function withImages(product) {
  return { ...product, images: productImages(product) }
}

export const httpCatalogue = {
  async list(query, signal, get) {
    const page = await get(`/products${query ? `?${query}` : ''}`, { signal })
    return {
      ...page,
      items: page.items.map(withImages),
      pages: Math.ceil(page.total / page.page_size),
    }
  },
  async detail(id, signal, get) {
    const product = await get(`/products/${encodeURIComponent(id)}`, { signal })
    return {
      ...withImages(product),
      related: Array.isArray(product.related)
        ? product.related.map(withImages)
        : [],
    }
  },
}
