import { StrictMode } from 'react'
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, expect, it, vi } from 'vitest'
import { App } from '../app/App'
import { validateReset } from '../features/auth/passwordRecovery'

vi.hoisted(() => vi.stubEnv('VITE_PASSWORD_RECOVERY_ENABLED', 'true'))

const email = 'demo@example.com'
const newLink = () =>
  '/reset-password#token=' +
  crypto.randomUUID().replaceAll('-', '') +
  'Q'.repeat(11)
const byLabel = (name) => screen.getByLabelText(name, { exact: true })
const button = (name) => screen.getByRole('button', { name })
const link = (name) => screen.getByRole('link', { name })
const fill = (name, value) =>
  fireEvent.change(byLabel(name), { target: { value } })
const response = (status = 202, headers = {}) =>
  Response.json(
    { message: 'ok', detail: 'Private server diagnostics' },
    { status, headers },
  )

function visit(path, stub = vi.fn()) {
  vi.stubGlobal('fetch', stub)
  history.replaceState(null, '', path)
  render(
    <StrictMode>
      <App />
    </StrictMode>,
  )
  return stub
}
afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
  sessionStorage.clear()
  localStorage.clear()
})

it('accepts a replacement fragment in the same tab without reusing previous input', () => {
  visit(newLink())
  fill('New password', crypto.randomUUID())
  act(() => {
    history.pushState(null, '', newLink())
    window.dispatchEvent(new Event('hashchange'))
  })
  expect(location.hash).toBe('')
  expect(byLabel('New password')).toHaveValue('')
})

it('navigates from login, validates, blocks repeat submissions and supports history', async () => {
  let release
  const stub = visit(
    '/login',
    vi.fn(
      () =>
        new Promise((resolve) => {
          release = resolve
        }),
    ),
  )
  fireEvent.click(link('Forgot password?'))
  expect(location.pathname).toBe('/forgot-password')
  fireEvent.click(button('Send reset link'))
  expect(byLabel('Email address')).toHaveFocus()
  fill('Email address', 'bad')
  fireEvent.click(button('Send reset link'))
  expect(screen.getByText(/Enter a valid email/)).toHaveAttribute(
    'aria-live',
    'polite',
  )
  expect(stub).not.toHaveBeenCalled()
  fill('Email address', email)
  const form = byLabel('Email address').form
  fireEvent.submit(form)
  fireEvent.submit(form)
  expect(button(/Sending/)).toBeDisabled()
  expect(stub).toHaveBeenCalledTimes(1)
  expect(JSON.parse(stub.mock.calls[0][1].body)).toEqual({ email })
  await act(async () => release(response()))
  expect(
    screen.getByRole('heading', { name: 'Check your email' }),
  ).toHaveFocus()
  expect(button(/Resend in/)).toBeDisabled()
  fireEvent.click(button('Change email'))
  expect(byLabel('Email address')).toHaveValue(email)
  history.back()
  await screen.findByRole('heading', { name: 'Welcome back' })
  history.forward()
  await screen.findByRole('heading', { name: 'Forgot your password?' })
})

it('allows resend after a minute and restarts the countdown', async () => {
  vi.useFakeTimers()
  const stub = visit(
    '/forgot-password',
    vi.fn(async () => response()),
  )
  fill('Email address', email)
  await act(async () => fireEvent.click(button('Send reset link')))
  expect(button(/Resend in 60s/)).toBeDisabled()
  for (let i = 0; i < 60; i++)
    await act(async () => vi.advanceTimersByTimeAsync(1000))
  await act(async () => fireEvent.click(button('Resend link')))
  expect(stub).toHaveBeenCalledTimes(2)
  expect(button(/Resend in 60s/)).toBeDisabled()
})

it.each([0, 422, 429, 503])(
  'shows safe errors and handles retry after status %i',
  async (status) => {
    visit(
      '/forgot-password',
      vi.fn(async () => {
        if (!status) throw new TypeError('Private network diagnostic')
        return response(status, { 'Retry-After': '14' })
      }),
    )
    fill('Email address', email)
    fireEvent.click(button('Send reset link'))
    const message = await screen.findByText(
      /Unable to reach|check your entries|Too many requests|temporarily unavailable/,
    )
    expect(message).toHaveAttribute('role', 'status')
    expect(screen.queryByText(/Private/)).toBeNull()
    if (status === 429) expect(button('Try again in 14s')).toBeDisabled()
  },
)

it.each([
  '/reset-password',
  '/reset-password#token=broken',
  '/reset-password?token=invalid',
])('handles missing or malformed inputs safely, case %#', (path) => {
  const stub = visit(path)
  expect(
    screen.getByRole('heading', { name: /no longer available/ }),
  ).toHaveFocus()
  expect(location.href.endsWith('/reset-password')).toBe(true)
  fireEvent.click(link('Request a new link'))
  fireEvent.click(link('Back to login'))
  expect(location.pathname).toBe('/login')
  expect(stub).not.toHaveBeenCalled()
})

it('preserves a fragment across StrictMode and session restoration, then clears the session and replaces history', async () => {
  sessionStorage.setItem('dryleaf.access_token', crypto.randomUUID())
  const path = newLink()
  const stub = visit(
    path,
    vi.fn(async (url) =>
      url.endsWith('/auth/me')
        ? Response.json({ role: 'seller', id: 7 })
        : response(200),
    ),
  )
  await waitFor(() => expect(stub).toHaveBeenCalled())
  expect(location.hash).toBe('')
  expect(screen.getByText(/8–128 characters/)).toBeVisible()
  for (const field of ['New password', 'Confirm new password'])
    expect(byLabel(field)).toHaveAttribute('autocomplete', 'new-password')
  fireEvent.click(button('Show new password'))
  expect(byLabel('New password')).toHaveAttribute('type', 'text')
  expect(byLabel('Confirm new password')).toHaveAttribute('type', 'password')
  fireEvent.click(button('Hide new password'))
  fireEvent.click(button('Show confirmation password'))
  expect(byLabel('Confirm new password')).toHaveAttribute('type', 'text')
  const secret = ' ' + crypto.randomUUID() + ' '
  fill('New password', secret)
  fill('Confirm new password', crypto.randomUUID())
  expect(screen.getByText('Passwords do not match.')).toBeVisible()
  fireEvent.click(button('Reset password'))
  fill('Confirm new password', secret)
  expect(screen.queryByText('Passwords do not match.')).toBeNull()
  const user = userEvent.setup()
  await user.click(byLabel('Confirm new password'))
  await user.keyboard('{Enter}')
  const success = await screen.findByText(
    /password has been updated successfully/,
  )
  expect(success).toHaveAttribute('role', 'status')
  expect(location.pathname).toBe('/login')
  const [url, options] = stub.mock.calls.at(-1)
  expect(
    url.endsWith('/auth/reset-password') && options.method === 'POST',
  ).toBe(true)
  const body = JSON.parse(options.body)
  expect(
    body.token === path.split('=')[1] &&
      body.new_password === secret &&
      body.confirm_password === secret,
  ).toBe(true)
  expect(sessionStorage.length + localStorage.length).toBe(0)
  expect(history.state).toEqual({})
})

it('retains a link on a temporary failure and removes it on an expired response', async () => {
  const stub = visit(
    newLink(),
    vi
      .fn()
      .mockResolvedValueOnce(response(503))
      .mockResolvedValueOnce(response(400)),
  )
  const secret = crypto.randomUUID()
  fill('New password', secret)
  fill('Confirm new password', secret)
  fireEvent.click(button('Reset password'))
  expect(button(/Updating/)).toBeDisabled()
  await screen.findByText(/temporarily unavailable/)
  fireEvent.click(button('Reset password'))
  await screen.findByRole('heading', { name: /no longer available/ })
  expect(stub).toHaveBeenCalledTimes(2)
  expect(document.querySelectorAll('input')).toHaveLength(0)
})

it('counts Unicode code points and preserves spaces for the shared password policy', () => {
  for (const size of [7, 8, 128, 129]) {
    const value = ' ' + '🌿'.repeat(size - 2) + ' '
    const errors = validateReset({
      new_password: value,
      confirm_password: value,
    })
    expect(Boolean(errors.new_password)).toBe(size === 7 || size === 129)
  }
})
