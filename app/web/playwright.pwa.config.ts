import { defineConfig, devices } from '@playwright/test'

export default defineConfig({
  testDir: './tests/pwa',
  outputDir: './test-results/pwa',
  use: {
    ...devices['Pixel 7'],
    baseURL: 'http://127.0.0.1:3101',
    launchOptions: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH
      ? { executablePath: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH, args: ['--no-sandbox'] }
      : {}
  },
  webServer: {
    command: 'node .output/server/index.mjs',
    env: { PORT: '3101', HOST: '127.0.0.1' },
    url: 'http://127.0.0.1:3101/login',
    reuseExistingServer: false
  }
})
