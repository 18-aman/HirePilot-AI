import { defineConfig, devices } from '@playwright/test'

export default defineConfig({
  testDir: './tests',
  testMatch: '**/*.spec.ts',
  use: { baseURL: 'http://127.0.0.1:4174', trace: 'retain-on-failure' },
  webServer: [{
    command: 'node ./tests/stub-upstream.mjs',
    url: 'http://127.0.0.1:4175/candidate.html',
    reuseExistingServer: false,
  }, {
    env: { HIREPILOT_API_TARGET: 'http://127.0.0.1:4175' },
    command: 'node ./node_modules/vite/bin/vite.js --host 127.0.0.1 --port 4174 --strictPort',
    url: 'http://127.0.0.1:4174/app/',
    reuseExistingServer: false,
  }],
  projects: [{ name: 'chromium', use: {
    ...devices['Desktop Chrome'],
    launchOptions: process.env.HIREPILOT_CHROMIUM_PATH
      ? { executablePath: process.env.HIREPILOT_CHROMIUM_PATH } : undefined,
  } }],
})
