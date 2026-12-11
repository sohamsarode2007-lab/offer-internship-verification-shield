import { defineConfig, devices } from '@playwright/test'
import { randomBytes } from 'node:crypto'

const db = 'sqlite:///./frontend/e2e-test.db'
const pepper = process.env.E2E_PEPPER ?? randomBytes(32).toString('hex')
const baseEnv = {
  ...process.env,
  DATABASE_URL: db,
  INDICATOR_PEPPER: pepper,
  INDICATOR_KEY_VERSION: '1',
  // run-e2e.mjs seeds simulated VIT Pune reports; they are visible (and labelled) only in demo mode.
  DEMO_MODE: '1',
  RATE_LIMIT: '100/minute',
  ALLOWED_ORIGINS: 'http://localhost:5173,http://127.0.0.1:5173,http://127.0.0.1:5174',
  LINK_LOOKUPS: '0',
  INFRA_AGE_LOOKUPS: '0',
  CAREERS_PAGE_LOOKUPS: '0',
  WEB_LOOKUP: '0',
  RDAP_LOOKUPS: '0',
  DATA_GOV_IN_API_KEY: '',
  WEB_RISK_API_KEY: '',
  TAVILY_API_KEY: '',
}

export default defineConfig({
  testDir: './playwright',
  fullyParallel: false,
  workers: 1,
  reporter: 'list',
  timeout: 90_000,
  expect: { timeout: 15_000 },
  outputDir: 'test-results',
  use: {
    baseURL: 'http://127.0.0.1:5173', trace: 'retain-on-failure', ...devices['Desktop Chrome'],
    // Optional: PLAYWRIGHT_CHANNEL=msedge (or chrome) uses an installed, signed browser. Needed on
    // Windows PCs whose Application Control policy blocks Playwright's downloaded Chromium.
    ...(process.env.PLAYWRIGHT_CHANNEL ? { channel: process.env.PLAYWRIGHT_CHANNEL } : {}),
  },
  projects: [
    { name: 'desktop', use: { viewport: { width: 1440, height: 900 } } },
    { name: 'mobile', use: { viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true } },
  ],
  webServer: [
    {
      // As in run_demo: fixed DNS answers for the 5 fictional company domains only, plus the fictional
      // company register (MCA_DB_PATH, set by run-e2e.mjs).
      command: `${process.env.PYTHON ?? (process.platform === 'win32' ? '.venv\\Scripts\\python.exe' : 'python')} scripts/run_demo_server.py --host 127.0.0.1 --port 8000`,
      cwd: '..',
      url: 'http://127.0.0.1:8000/health',
      reuseExistingServer: false,
      timeout: 60_000,
      env: baseEnv,
    },
    {
      command: 'npm run dev',
      url: 'http://127.0.0.1:5173',
      reuseExistingServer: false,
      timeout: 60_000,
      env: { ...process.env, VITE_API_URL: '', VITE_DEMO: '' },
    },
    {
      // Demo build (VITE_DEMO=1, demo letters picker) for demo.spec.ts.
      command: 'npx vite --host 127.0.0.1 --port 5174 --strictPort',
      url: 'http://127.0.0.1:5174',
      reuseExistingServer: false,
      timeout: 60_000,
      env: { ...process.env, VITE_API_URL: '', VITE_DEMO: '1' },
    },
  ],
})
