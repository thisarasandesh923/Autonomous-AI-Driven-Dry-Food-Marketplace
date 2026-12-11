import baseline from './playwright.config.js'

const origin = 'http://127.0.0.1:55173'
const api = 'http://127.0.0.1:8000'
const database = 'dryleaf_sprint2_integration'
if (
  process.env.DRYLEAF_PG_DATABASE !== database ||
  process.env.DRYLEAF_LIVE_API !== api ||
  process.env.VITE_API_URL !== api ||
  process.env.VITE_DATA_MODE !== 'api' ||
  !process.env.DRYLEAF_PG_PYTHON
) {
  throw new Error(
    'Use the Final Integration PostgreSQL runner in explicit API mode.',
  )
}

export default {
  ...baseline,
  testMatch:
    /(?:seller-postgres|seller-center|seller-integration|auth-integration|buyer-journey|marketplace|orders-integration|storefront|login|register)\.spec\.js$/,
  retries: 0,
  workers: 1,
  outputDir: './test-results/postgres-final-integration',
  // Do not write bearer tokens or request credentials to browser traces.
  use: { ...baseline.use, baseURL: origin, trace: 'off' },
  // The verified runner owns the dedicated Vite process and its environment.
  webServer: undefined,
}
