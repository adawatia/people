import { defineConfig } from '@playwright/test'

const production = process.env.PLAYWRIGHT_PRODUCTION === '1'

export default defineConfig({
  testDir: './tests/auth',
  outputDir: './test-results/auth',
  timeout: 30000,
  workers: 1,
  use: {
    baseURL: 'http://127.0.0.1:3100',
    serviceWorkers: 'block',
    launchOptions: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH
      ? { executablePath: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH, args: ['--no-sandbox'] }
      : {}
  },
  webServer: {
    command: production ? 'node .output/server/index.mjs' : 'pnpm dev --host 127.0.0.1 --port 3100',
    env: production ? { PORT: '3100', HOST: '127.0.0.1' } : {},
    url: 'http://127.0.0.1:3100/login',
    reuseExistingServer: !production,
    timeout: 120000
  }
})
