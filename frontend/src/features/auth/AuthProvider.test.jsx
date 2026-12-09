import { act, renderHook, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { AuthProvider } from './AuthProvider'
import { useAuth } from './AuthContext'

const user = {
  id: 1,
  role: 'seller',
  name: 'Seller',
  email: 'seller@example.com',
}
const reply = (status, data) => ({
  status,
  ok: status < 400,
  json: async () => data,
})

function setup(patch) {
  vi.stubGlobal(
    'fetch',
    vi.fn(async (url, options) => {
      const { pathname } = new URL(url)
      if (pathname === '/auth/me') return reply(200, user)
      if (pathname === '/auth/login')
        return reply(200, {
          user,
          access_token: 'new-token',
          token_type: 'bearer',
        })
      return patch(options)
    }),
  )
  return renderHook(useAuth, { wrapper: AuthProvider }).result
}

beforeEach(() => sessionStorage.setItem('dryleaf.access_token', 'old-token'))
afterEach(() => {
  sessionStorage.clear()
  vi.unstubAllGlobals()
})

it.each([401, 403])(
  'handles a current mutation response of %s without retrying it',
  async (status) => {
    const patch = vi.fn(() => reply(status, { detail: 'Rejected' }))
    const auth = setup(patch)
    await waitFor(() => expect(auth.current.user).toEqual(user))
    await act(async () => {
      await expect(
        auth.current.request('PATCH', '/seller/products/1', {
          body: { price: '12.50' },
        }),
      ).rejects.toMatchObject({ status })
    })
    expect(patch).toHaveBeenCalledTimes(1)
    expect(patch.mock.calls[0][0].headers.Authorization).toBe(
      'Bearer old-token',
    )
    expect(auth.current.token).toBe(status === 401 ? null : 'old-token')
    expect(sessionStorage.getItem('dryleaf.access_token')).toBe(
      auth.current.token,
    )
  },
)

it('ignores a late 401 from a replaced session', async () => {
  let resolve
  const auth = setup(
    () =>
      new Promise((done) => {
        resolve = done
      }),
  )
  await waitFor(() => expect(auth.current.user).toEqual(user))
  const oldRequest = auth.current
    .request('PATCH', '/seller/products/1', { body: { price: '12.50' } })
    .catch((error) => error)
  await act(async () => auth.current.login({}))
  await act(async () => {
    resolve(reply(401, { detail: 'Expired' }))
    expect(await oldRequest).toMatchObject({ status: 401 })
  })
  expect(auth.current.token).toBe('new-token')
  expect(sessionStorage.getItem('dryleaf.access_token')).toBe('new-token')
})
