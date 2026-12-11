import { expect, test } from '@playwright/test'

const email = process.env.DRYLEAF_PERSISTENCE_EMAIL
const password = process.env.DRYLEAF_PERSISTENCE_PASSWORD

test.skip(
  !email || !password || process.env.DRYLEAF_PG_TARGET !== 'docker',
  'Requires the explicit Docker PostgreSQL persistence runner.',
)

test('seller listing remains available after browser refresh', async ({
  page,
}) => {
  const productName = process.env.DRYLEAF_PERSISTENCE_PRODUCT
  await page.goto('/login')
  await page.getByLabel('Email address').fill(email)
  await page.getByLabel('Password', { exact: true }).fill(password)
  await page.getByRole('button', { name: 'Log in', exact: true }).click()
  await expect(page).toHaveURL(/\/seller\/dashboard$/)
  await page.getByRole('link', { name: 'My Products', exact: true }).click()
  await expect(page.getByRole('heading', { name: productName })).toBeVisible()
  await page.reload()
  await expect(page.getByRole('heading', { name: productName })).toBeVisible()
})
