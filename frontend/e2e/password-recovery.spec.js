import { randomBytes, randomUUID } from 'node:crypto'
import { execFileSync } from 'node:child_process'
import AxeBuilder from '@axe-core/playwright'
import { expect, test } from '@playwright/test'

const apiPort = process.env.GITHUB_ACTIONS === 'true' ? 18102 : 58102
const api = `http://127.0.0.1:${apiPort}`
const web = `http://127.0.0.1:${apiPort + 1}`
const inbox = 'http://127.0.0.1:8025/api/v1'
const resetSubject = 'Reset your DryLeaf password'
const changedSubject = 'Your DryLeaf password has been changed'
const unavailable = 'This link is no longer available'
const created = new Set()

test.skip(
  process.env.DRYLEAF_RECOVERY_ONLY !== '1' ||
    process.env.DRYLEAF_RECOVERY_MODE !== 'test' ||
    process.env.DRYLEAF_LIVE_API !== api,
  'Requires the verified local recovery test runner.',
)

async function messages(request, email) {
  const response = await request.get(inbox + '/search', {
    params: { query: 'to:' + email },
  })
  expect(response.status()).toBe(200)
  return (await response.json()).messages.filter(
    (m) =>
      m.To.length === 1 &&
      m.To[0].Address === email &&
      [resetSubject, changedSubject].includes(m.Subject),
  )
}

test.afterEach(async ({ request }) => {
  for (const email of created) {
    const ids = (await messages(request, email)).map((m) => m.ID)
    // Mailpit interprets an empty list as a request to delete the entire inbox.
    if (
      ids.length &&
      ids.every((id) => typeof id === 'string' && /^[a-zA-Z0-9_-]+$/.test(id))
    ) {
      expect(
        (
          await request.delete(inbox + '/messages', { data: { IDs: ids } })
        ).ok(),
      ).toBe(true)
    }
    expect((await messages(request, email)).length).toBe(0)
  }
  created.clear()
})

async function account(request, role, prefix = role) {
  const email = prefix + '-' + randomUUID().replaceAll('-', '') + '@example.com'
  const password = randomBytes(20).toString('hex')
  const response = await request.post(api + '/auth/register', {
    data: { name: 'Test Grower', email, password, role },
  })
  expect(response.status()).toBe(201)
  created.add(email)
  return { email, password }
}

async function mail(request, email, subject) {
  let found
  await expect
    .poll(
      async () => {
        found = (await messages(request, email)).find(
          (m) => m.Subject === subject,
        )
        return Boolean(found)
      },
      { timeout: 12000 },
    )
    .toBe(true)
  const response = await request.get(inbox + '/message/' + found.ID)
  expect(response.ok()).toBe(true)
  const { Text, HTML } = await response.json()
  if (subject === changedSubject) {
    expect(
      Text.includes('previous sessions') &&
        HTML.includes(web + '/login') &&
        !HTML.includes('#token='),
    ).toBe(true)
    return
  }
  const link = Text.split(/\s+/).find((s) =>
    s.startsWith(web + '/reset-password#token='),
  )
  expect(
    Boolean(link && HTML.includes(link) && /#token=[\w-]{43}$/.test(link)),
  ).toBe(true)
  return link
}

async function openLink(page, link) {
  await page.goto(link)
  await expect(
    page.getByRole('heading', { name: 'Create a new password' }),
  ).toBeVisible()
  expect(page.url() === web + '/reset-password').toBe(true)
  expect(
    await page.evaluate(
      (value) =>
        [sessionStorage, localStorage].every(
          (store) => !JSON.stringify(store).includes(value),
        ),
      link.split('=')[1],
    ),
  ).toBe(true)
}

async function submit(page, value) {
  await page.getByLabel('New password', { exact: true }).fill(value)
  const confirmation = page.getByLabel('Confirm new password', { exact: true })
  await confirmation.fill(value)
  await confirmation.press('Enter')
}

async function logIn(page, email, value) {
  await page.getByLabel('Email address').fill(email)
  await page.getByLabel('Password', { exact: true }).fill(value)
  await page.getByLabel('Password', { exact: true }).press('Enter')
}

async function capture(page, name) {
  await page.evaluate(() => document.fonts.ready)
  expect(
    await page.evaluate(
      () =>
        !location.hash &&
        !location.search &&
        [...document.querySelectorAll('input')].every((input) => !input.value),
    ),
  ).toBe(true)
  await page.screenshot({
    path: 'test-results/recovery-ui/' + name + '.png',
    fullPage: true,
    animations: 'disabled',
  })
}

for (const role of ['buyer', 'seller']) {
  test(
    role + ' can recover using real Mailpit and revoke earlier sessions',
    async ({ page, request }) => {
      const { email, password } = await account(request, role)
      const changed = randomBytes(20).toString('hex')
      const dashboard = page.getByRole('heading', {
        name: role === 'buyer' ? 'Welcome, Test Grower' : 'Inventory',
      })
      const problems = []
      page.on('pageerror', () => problems.push('script'))
      page.on('request', (req) => {
        if (
          req.url().includes('token=') ||
          ![api, web].includes(new URL(req.url()).origin)
        )
          problems.push('request')
      })
      await page.goto('/login')
      await logIn(page, email, password)
      await expect(dashboard).toBeVisible()
      const previous = await page.evaluate(() =>
        sessionStorage.getItem('dryleaf.access_token'),
      )
      expect(Boolean(previous)).toBe(true)
      await page.goto('/forgot-password')
      await page.getByLabel('Email address').fill(email)
      await page.getByRole('button', { name: 'Send reset link' }).click()
      await expect(
        page.getByRole('heading', { name: 'Check your email' }),
      ).toBeVisible()
      await capture(page, 'accepted')
      const link = await mail(request, email, resetSubject)
      await openLink(page, link)
      const headers = { Authorization: 'Bearer ' + previous }
      expect((await request.get(api + '/auth/me', { headers })).status()).toBe(
        200,
      )
      await submit(page, changed)
      await expect(
        page.getByText(/password has been updated successfully/),
      ).toBeVisible()
      await expect(page).toHaveURL(web + '/login')
      expect(
        await page.evaluate(
          () => sessionStorage.getItem('dryleaf.access_token') === null,
        ),
      ).toBe(true)
      await capture(page, 'success')
      await page.goBack()
      await expect(page).not.toHaveURL(/\/reset-password/)
      await page.goForward()
      await expect(page).toHaveURL(web + '/login')
      await mail(request, email, changedSubject)
      expect((await request.get(api + '/auth/me', { headers })).status()).toBe(
        401,
      )
      await logIn(page, email, password)
      await expect(page.getByText('Invalid email or password')).toBeVisible()
      await logIn(page, email, changed)
      await expect(dashboard).toBeVisible()
      await expect(page).toHaveURL(web + '/' + role + '/dashboard')
      await openLink(page, link)
      await submit(page, randomUUID())
      await expect(
        page.getByRole('heading', { name: unavailable }),
      ).toBeVisible()
      expect(problems).toEqual([])
    },
  )
}

test('missing, stale, unknown, network, mismatch, expired and rate limited requests', async ({
  page,
  request,
}) => {
  await page.goto('/reset-password')
  await expect(page.getByRole('heading', { name: unavailable })).toBeVisible()
  await capture(page, 'unavailable')
  await page.getByRole('link', { name: 'Request a new link' }).click()
  const emailField = page.getByLabel('Email address')
  await emailField.fill('invalid')
  await emailField.press('Enter')
  await expect(page.getByText(/Enter a valid email/)).toBeVisible()
  await emailField.fill('unknown-' + randomUUID() + '@example.com')
  await page.route('**/auth/forgot-password', (route) => route.abort(), {
    times: 1,
  })
  await emailField.press('Enter')
  await expect(page.getByText(/Unable to reach DryLeaf/)).toBeVisible()
  await emailField.press('Enter')
  await expect(
    page.getByRole('heading', { name: 'Check your email' }),
  ).toBeVisible()
  await page.getByRole('button', { name: 'Change email' }).click()
  const { email } = await account(request, 'buyer', 'expire')
  await emailField.fill(email)
  await emailField.press('Enter')
  const link = await mail(request, email, resetSubject)
  execFileSync(
    process.env.DRYLEAF_PG_PYTHON,
    ['-B', '../backend/tests/expire_recovery_fixture.py', email],
    { stdio: 'ignore' },
  )
  await page.evaluate(() =>
    sessionStorage.setItem('dryleaf.access_token', 'stale'),
  )
  await openLink(page, link)
  await page.getByLabel('New password', { exact: true }).fill(randomUUID())
  await page
    .getByLabel('Confirm new password', { exact: true })
    .fill(randomUUID())
  await expect(page.getByText('Passwords do not match.')).toBeVisible()
  await submit(page, randomUUID())
  await expect(page.getByRole('heading', { name: unavailable })).toBeVisible()
  await page.getByRole('link', { name: 'Request a new link' }).click()
  for (let i = 0; i < 22; i++) {
    const res = await request.post(api + '/auth/forgot-password', {
      data: { email: 'unknown@example.com' },
    })
    if (res.status() === 429) break
    expect(res.status()).toBe(202)
  }
  await emailField.fill('unknown@example.com')
  await emailField.press('Enter')
  await expect(page.getByText(/Too many requests/)).toBeVisible()
})

for (const width of [320, 375, 390, 768, 1024, 1366, 1440]) {
  test(
    'recovery layout, keyboard focus and accessibility at ' + width + 'px',
    async ({ page }) => {
      const errors = []
      page.on('console', (msg) => {
        if (msg.type() === 'error') errors.push('console')
      })
      page.on('pageerror', () => errors.push('script'))
      await page.setViewportSize({ width, height: width < 400 ? 812 : 960 })
      await page.emulateMedia({ reducedMotion: 'reduce' })
      await page.goto('/login')
      const forgot = page.getByRole('link', { name: 'Forgot password?' })
      await forgot.focus()
      await expect(forgot).toBeFocused()
      await capture(page, 'login-' + width)
      if (width <= 390) {
        const logo = await page.locator('.dryleaf-brand').boundingBox()
        const menu = await page.locator('.dl-menu-button').boundingBox()
        expect(
          Math.abs(logo.y + logo.height / 2 - menu.y - menu.height / 2),
        ).toBeLessThan(2)
      }
      await page.keyboard.press('Enter')
      for (const name of ['forgot', 'reset', 'invalid']) {
        if (name === 'reset')
          await openLink(
            page,
            web +
              '/reset-password#token=' +
              randomBytes(32).toString('base64url'),
          )
        if (name === 'invalid') await page.goto('/reset-password')
        await expect(page.locator('#recovery-title')).toBeFocused()
        await capture(page, name + '-' + width)
        if (name === 'reset') {
          const button = page.getByRole('button', { name: 'Reset password' })
          const before = await button.boundingBox()
          await button.click()
          await expect(
            page.getByText('Confirm your new password.'),
          ).toBeVisible()
          expect((await button.boundingBox()).y).toBeCloseTo(before.y, 0)
        }
        expect(
          await page.evaluate(() => {
            const elements = [
              ...document.querySelectorAll(
                '.dl-recovery :is(h1,p,label,input,button,a)',
              ),
            ].filter((el) => el.clientWidth > 1 && el.clientHeight > 1)
            return (
              document.documentElement.scrollWidth <= innerWidth &&
              elements.every(
                (el) =>
                  el.getBoundingClientRect().right <= innerWidth + 1 &&
                  el.getBoundingClientRect().left >= 0 &&
                  el.scrollWidth <= el.clientWidth + 1,
              )
            )
          }),
        ).toBe(true)
        const results = await new AxeBuilder({ page })
          .withTags(['wcag2a', 'wcag2aa', 'wcag21aa', 'wcag22aa'])
          .analyze()
        expect(results.violations.map((v) => v.id)).toEqual([])
      }
      expect(errors).toEqual([])
    },
  )
}
