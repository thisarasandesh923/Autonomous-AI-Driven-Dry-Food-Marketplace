const productsPath = '/seller/products'
const productPath = (id) => `${productsPath}/${encodeURIComponent(id)}`

export const sellerApi = {
  dashboard: (get, signal) => get('/seller/dashboard', { signal }),
  products: (request, signal) => request('GET', productsPath, { signal }),
  create: (request, body, signal) =>
    request('POST', productsPath, { body, signal, fieldAliases: {} }),
  update: (request, id, body, signal) =>
    request('PATCH', productPath(id), { body, signal, fieldAliases: {} }),
  availability: (request, id, isActive, signal) =>
    request('PATCH', `${productPath(id)}/availability`, {
      body: { is_active: isActive },
      signal,
    }),
}
