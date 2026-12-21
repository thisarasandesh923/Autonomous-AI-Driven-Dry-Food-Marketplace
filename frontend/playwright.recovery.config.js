import { defineConfig } from '@playwright/test'
import base from './playwright.config.js'

const recovery = process.env.DRYLEAF_RECOVERY_ONLY === '1'
const hosted = recovery && process.env.GITHUB_ACTIONS === 'true'
const apiPort = hosted ? 18102 : 58102
if (
  process.env.DRYLEAF_RECOVERY_MODE !== 'test' ||
  process.env.VITE_API_URL !== `http://127.0.0.1:${apiPort}`
)
  throw new Error('Use the isolated recovery runner.')

const demo = process.env.VITE_DATA_MODE === 'demo'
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
    baseURL: `http://127.0.0.1:${apiPort + 1}`,
    actionTimeout: 8000,
    navigationTimeout: 10000,
    trace: 'off',
    video: 'off',
    screenshot: 'off',
  },
})
