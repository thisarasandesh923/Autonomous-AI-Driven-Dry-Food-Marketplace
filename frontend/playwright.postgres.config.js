import baseline from './playwright.config.js'

const origin = 'http://127.0.0.1:55173'
const database = process.env.DB_NAME || ''
if (!/^dryleaf_stage06_fullstack(?:_[a-f0-9]{8})?$/.test(database)) {
  throw new Error('Start this Playwright configuration with the PostgreSQL full-stack runner.')
}

export default {
  ...baseline,
  testMatch:
    /(?:seller-postgres|seller-integration|auth-integration)\.spec\.js$/,
  retries: 0,
  workers: 1,
  outputDir: `./test-results/postgres-stage06/${database}`,
  // Do not write bearer tokens or request credentials to browser traces.
  use: { ...baseline.use, baseURL: origin, trace: 'off' },
  webServer: {
    command: 'npm run dev -- --port 55173 --strictPort',
    url: origin,
    reuseExistingServer: false,
    // Do not pass database credentials or the signing secret to Vite.
    env: {
      DB_PASSWORD: '',
      JWT_SECRET_KEY: '',
      DRYLEAF_STAGE06_DB_PASSWORD: '',
    },
  },
}
