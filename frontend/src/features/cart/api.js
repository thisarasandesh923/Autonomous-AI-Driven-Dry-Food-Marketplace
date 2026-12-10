export const cartApi = {
  read: (request, signal) => request('GET', '/buyer/cart', { signal }),
  add: (request, productId, quantity) =>
    request('POST', '/buyer/cart/items', {
      body: { product_id: productId, quantity },
    }),
  update: (request, id, quantity) =>
    request('PATCH', `/buyer/cart/items/${id}`, { body: { quantity } }),
  remove: (request, id) => request('DELETE', `/buyer/cart/items/${id}`),
  checkout: (request, delivery, key, replayOnly = false) =>
    request('POST', '/buyer/orders', {
      body: { delivery, payment_method: 'TEST_PAYMENT' },
      headers: {
        'Idempotency-Key': key,
        ...(replayOnly ? { 'Idempotency-Replay-Only': 'true' } : {}),
      },
    }),
}
