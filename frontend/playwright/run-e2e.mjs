import { randomBytes } from 'node:crypto'
import { spawnSync } from 'node:child_process'
import { existsSync, rmSync } from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const frontend = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const dbPath = path.join(frontend, 'e2e-test.db')
if (!dbPath.startsWith(frontend + path.sep)) throw new Error('E2E database path escaped frontend directory')
for (const suffix of ['', '-wal', '-shm']) if (existsSync(dbPath + suffix)) rmSync(dbPath + suffix)
// The server that playwright.config.ts starts must use this pepper (report tokens depend on it).
process.env.E2E_PEPPER = randomBytes(32).toString('hex')

// Seed the simulated VIT Pune reports (DEMO_MODE only; fictional senders) into the fresh e2e database.
const python = process.env.PYTHON ?? (process.platform === 'win32' ? path.join('.venv', 'Scripts', 'python.exe') : 'python')
const seed = spawnSync(python, [path.join('scripts', 'seed_demo_reports.py')], {
  cwd: path.resolve(frontend, '..'), stdio: 'inherit',
  env: { ...process.env, DEMO_MODE: '1', DATABASE_URL: 'sqlite:///./frontend/e2e-test.db', INDICATOR_PEPPER: process.env.E2E_PEPPER, INDICATOR_KEY_VERSION: '1' },
})
if (seed.error) throw seed.error
if (seed.status !== 0) throw new Error('Seeding the simulated VIT Pune reports failed')

// The fictional company register run_demo loads (13 made-up companies), in a fresh e2e copy.
const registryPath = path.join(frontend, 'e2e-registry.sqlite3')
if (existsSync(registryPath)) rmSync(registryPath)
const registry = spawnSync(python, [path.join('scripts', 'load_mca_master.py'), path.join('tests', 'fixtures', 'offers', 'company_registry.csv'), '--db', registryPath], {
  cwd: path.resolve(frontend, '..'), stdio: 'inherit',
})
if (registry.error) throw registry.error
if (registry.status !== 0) throw new Error('Loading the fictional company register failed')
process.env.MCA_DB_PATH = registryPath

const playwrightCli = path.join(frontend, 'node_modules', 'playwright', 'cli.js')
const result = spawnSync(process.execPath, [playwrightCli, 'test', '--config', 'playwright.config.ts'], { cwd: frontend, env: process.env, stdio: 'inherit' })
if (result.error) throw result.error
process.exitCode = result.status ?? 1
