const list = (get, path, { page, page_size, status }, signal) => {
  const query = new URLSearchParams({ page })
  if (page_size) query.set('page_size', page_size)
  if (status) query.set('status', status)
  return get(`${path}?${query}`, { signal })
}

const buyerPath = '/buyer/orders'
const sellerPath = '/seller/orders'

export const orderApi = {
  buyerOrders: (get, query, signal) => list(get, buyerPath, query, signal),
  buyerOrder: (get, id, signal) => get(`${buyerPath}/${id}`, { signal }),
  sellerOrders: (get, query, signal) => list(get, sellerPath, query, signal),
  sellerOrder: (get, id, signal) => get(`${sellerPath}/${id}`, { signal }),
  updateStatus: (request, id, status) =>
    request('PATCH', `${sellerPath}/${id}/status`, { body: { status } }),
}
