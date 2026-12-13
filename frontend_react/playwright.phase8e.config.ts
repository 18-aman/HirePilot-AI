import { defineConfig } from '@playwright/test'

export default defineConfig({
  testDir: './tests',
  testMatch: 'phase8e.e2e.ts',
  workers: 1,
  timeout: 110_000,
  use: {
    baseURL: 'http://127.0.0.1:4185',
    launchOptions: process.env.HIREPILOT_CHROMIUM_PATH
      ? { executablePath: process.env.HIREPILOT_CHROMIUM_PATH } : undefined,
  },
  webServer: {
    command: 'node ./node_modules/vite/bin/vite.js --host 127.0.0.1 --port 4185 --strictPort',
    env: { HIREPILOT_API_TARGET: 'http://127.0.0.1:8185' },
    url: 'http://127.0.0.1:4185/app/',
    reuseExistingServer: process.env.HIREPILOT_REUSE_FIXTURE_VITE === '1',
  },
})
