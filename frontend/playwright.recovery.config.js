import { defineConfig } from '@playwright/test'
import base from './playwright.config.js'

if (
  process.env.DRYLEAF_RECOVERY_MODE !== 'test' ||
  process.env.VITE_API_URL !== 'http://127.0.0.1:58102'
)
  throw new Error('Use the isolated recovery runner.')

const demo = process.env.VITE_DATA_MODE === 'demo'
const recovery = process.env.DRYLEAF_RECOVERY_ONLY === '1'
export default defineConfig({
  ...base,
  workers: 1,
  retries: 0,
  webServer: undefined,
  reporter: './e2e/safe-reporter.js',
  preserveOutput: 'never',
  outputDir: './test-results/isolated-live',
  testMatch: demo
    ? /frontend-demo\.spec\.js$/
    : recovery
      ? /password-recovery\.spec\.js$/
      : /\.spec\.js$/,
  testIgnore:
    demo || recovery
      ? []
      : /(?:frontend-demo|password-recovery|docker-persistence)\.spec\.js$/,
  use: {
    ...base.use,
    baseURL: 'http://127.0.0.1:58103',
    actionTimeout: 8000,
    navigationTimeout: 10000,
    trace: 'off',
    video: 'off',
    screenshot: 'off',
  },
})
