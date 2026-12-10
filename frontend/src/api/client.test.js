import { afterEach, expect, it, vi } from 'vitest'
import { api } from './client'
afterEach(() => vi.unstubAllGlobals())
for (const [status, detail, fields] of [
  [401, 'Invalid email or password', {}],
  [409, 'Email already registered', {}],
  [
    422,
    [{ loc: ['body', 'name'], msg: 'Name is required' }],
    { fullName: 'Name is required' },
  ],
])
  it(`parses API error ${status}`, async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => ({
        ok: false,
        status,
        json: async () => ({ detail }),
      })),
    )
    await expect(api.post('/auth/register', {})).rejects.toMatchObject({
      status,
      fields,
    })
  })
it('reports network failures', async () => {
  vi.stubGlobal(
    'fetch',
    vi.fn().mockRejectedValue(new TypeError('Failed to fetch')),
  )
  await expect(api.get('/auth/me')).rejects.toMatchObject({
    status: 0,
    message: expect.stringContaining('Unable to reach DryLeaf'),
  })
})

it('sends PATCH JSON and handles an empty successful response', async () => {
  const fetch = vi.fn(async () => new Response(null, { status: 204 }))
  vi.stubGlobal('fetch', fetch)
  const { signal } = new AbortController()
  await expect(
    api.patch(
      '/seller/products/1',
      { price: '12.50' },
      { signal, token: 'test-token' },
    ),
  ).resolves.toBeNull()
  expect(fetch).toHaveBeenCalledWith(
    expect.stringContaining('/seller/products/1'),
    expect.objectContaining({
      method: 'PATCH',
      signal,
      body: '{"price":"12.50"}',
      headers: expect.objectContaining({
        Authorization: 'Bearer test-token',
        'Content-Type': 'application/json',
      }),
    }),
  )
})

it('sends the checkout idempotency key alongside the buyer token', async () => {
  const fetch = vi.fn(async () => new Response('{"id":101}', { status: 201 }))
  vi.stubGlobal('fetch', fetch)
  await expect(
    api.post(
      '/buyer/orders',
      { payment_method: 'TEST_PAYMENT' },
      {
        token: 'buyer-token',
        idempotencyKey: 'checkout-101',
      },
    ),
  ).resolves.toEqual({ id: 101 })
  expect(fetch).toHaveBeenCalledWith(
    expect.stringContaining('/buyer/orders'),
    expect.objectContaining({
      method: 'POST',
      headers: expect.objectContaining({
        Authorization: 'Bearer buyer-token',
        'Idempotency-Key': 'checkout-101',
      }),
    }),
  )
})

it('does not swallow an aborted response body', async () => {
  const abort = new DOMException('Aborted', 'AbortError')
  vi.stubGlobal(
    'fetch',
    vi.fn(async () => ({
      ok: true,
      json: async () => {
        throw abort
      },
    })),
  )
  await expect(api.patch('/seller/products/1', {})).rejects.toBe(abort)
})

it('maps nested checkout delivery validation to the form field', async () => {
  vi.stubGlobal(
    'fetch',
    vi.fn(async () =>
      Response.json(
        {
          detail: [
            {
              loc: ['body', 'delivery', 'postal_code'],
              msg: 'Invalid postal code',
            },
          ],
        },
        { status: 422 },
      ),
    ),
  )
  await expect(
    api.post('/buyer/orders', { delivery: {} }),
  ).rejects.toMatchObject({
    status: 422,
    fields: { postal_code: 'Invalid postal code' },
  })
})
