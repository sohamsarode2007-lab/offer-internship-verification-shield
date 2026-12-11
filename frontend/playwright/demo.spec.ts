import { expect, test, type Page, type TestInfo } from '@playwright/test'
import { mkdirSync, readFileSync } from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

// The backend runs with DEMO_MODE=1 and the simulated VIT Pune reports seeded by run-e2e.mjs
// (fixtures/demo/simulated_senders.csv). Every company, address and UPI ID here is fictional.
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..')
const BANNER = 'Demo data: the reports on this page are simulated for the VIT Pune pilot. They are not real student reports.'
const UPI_WARNING = 'This UPI ID (careerd•••@ybl) has been flagged in 6 reports from VIT Pune students (simulated demo data).'
const EMAIL_WARNING = 'This email address (pl•••@gmail.com) has been flagged in 12 reports from VIT Pune students (simulated demo data).'

const capture = (page: Page, testInfo: TestInfo, name: string) => {
  const dir = path.join(root, 'docs', 'screenshots')
  mkdirSync(dir, { recursive: true })
  return page.screenshot({ path: path.join(dir, `${name}-${testInfo.project.name}.png`), animations: 'disabled', fullPage: true })
}

// This file runs against the demo build (VITE_DEMO=1, see playwright.config.ts).
test.use({ baseURL: 'http://127.0.0.1:5174' })

const lf = (s: string) => s.replace(/\r\n/g, '\n')
const fixture = (file: string) => lf(readFileSync(path.join(root, 'fixtures', 'demo', file), 'utf8'))

async function checkSample(page: Page, file: string) {
  const text = fixture(file).trim()
  await page.goto('/')
  await page.getByLabel('Paste offer text').fill(text)
  await page.getByRole('button', { name: 'Check offer' }).click()
  await expect(page.getByRole('heading', { name: 'High risk', exact: true })).toBeVisible()
}

test('Corvane letter warns about a UPI ID flagged by VIT Pune students, then the placement cell lists it', async ({ page }, testInfo) => {
  await checkSample(page, 'scam_shared_upi_corvane.txt')
  const warning = page.getByText(UPI_WARNING)
  await expect(warning).toBeVisible()                                     // shown directly, not behind "Details"
  await expect(warning.locator('xpath=ancestor::details')).toHaveCount(0)
  await expect(page.getByText('careerdesk.fees@ybl')).toHaveCount(0)        // never the raw UPI ID
  await warning.scrollIntoViewIfNeeded()
  await capture(page, testInfo, 'vit-result-upi-warning')

  await page.getByRole('navigation', { name: 'Main navigation' }).getByRole('link', { name: 'Placement cell' }).click()
  await expect(page).toHaveURL(/\/placement-cell$/)
  await expect(page.getByRole('heading', { name: 'VIT Pune placement cell', level: 1 })).toBeVisible()
  await expect(page.getByText(BANNER)).toBeVisible()
  const senders = page.getByRole('table', { name: 'Senders targeting VIT Pune students' })
  const row = senders.getByRole('row').filter({ has: page.getByRole('rowheader', { name: /careerd•••@ybl/ }) })
  await expect(row).toBeVisible()
  await expect(row.getByText('Simulated')).toBeVisible()
  await expect(row.getByText('Flagged in 6 reports from VIT Pune students')).toBeVisible()
  await expect(senders.getByText('Disputed by the company, under review')).toBeVisible()
  await expect(senders.getByText(/talentbridge-jobs\.example/)).toHaveCount(0) // only 2 reports: never shown
  await capture(page, testInfo, 'vit-placement-cell')

  const downloadPromise = page.waitForEvent('download')
  await page.getByRole('link', { name: 'Export warning list' }).click()
  const download = await downloadPromise
  expect(download.suggestedFilename()).toBe('vit-pune-warning-list.csv')
  const csv = readFileSync((await download.path())!, 'utf8')
  expect(csv).toContain('careerd•••@ybl')
  expect(csv).toContain('simulated demo data')
  expect(csv).not.toContain('careerdesk.fees@ybl')
})

test('the gmail placement-desk letter warns with the exact report count', async ({ page }, testInfo) => {
  await checkSample(page, 'scam_gmail_placement_desk.txt')
  const warning = page.getByText(EMAIL_WARNING)
  await expect(warning).toBeVisible()
  await expect(page.getByText('placement.desk.vit@gmail.com')).toHaveCount(0)
  await warning.scrollIntoViewIfNeeded()
  await capture(page, testInfo, 'vit-result-email-warning')
})

/** Clicks a demo-letter button while holding back the /analyze response, checks the loading state, then releases it. */
async function pickWhileHeld(page: Page, label: string, stem: string, oldVerdict: string | null) {
  let release!: () => void
  const held = new Promise<void>(resolve => { release = resolve })
  await page.route('**/analyze', async route => { await held; await route.continue() })
  await page.getByRole('region', { name: 'Demo letters (fictional)' }).getByRole('button', { name: label, exact: true }).click()
  await expect(page.getByRole('button', { name: /Checking/ })).toBeVisible()
  if (oldVerdict) await expect(page.getByRole('heading', { name: oldVerdict, level: 1 })).toHaveCount(0)
  await expect(page.getByRole('heading', { level: 1, name: /No red flags found|Insufficient evidence|High risk/ })).toHaveCount(0)
  expect(lf(await page.getByLabel('Paste offer text').inputValue())).toBe(fixture(`${stem}.txt`))
  const answered = page.waitForResponse(response => response.url().endsWith('/analyze'))
  release()
  await answered
  await page.unroute('**/analyze')
}

test('demo letters: buttons 1, 7 and 6 each run in one click and no old verdict lingers', async ({ page }) => {
  await page.goto('/')
  const picker = page.getByRole('region', { name: 'Demo letters (fictional)' })
  await expect(picker.getByText('All companies in these letters are fictional.')).toBeVisible()

  await pickWhileHeld(page, 'Emberlake: genuine offer', 'legit_emberlake', null)
  await expect(page.getByRole('heading', { name: 'No red flags found', level: 1 })).toBeVisible()
  await expect(page.getByText('0 / 100', { exact: true })).toBeVisible()

  await pickWhileHeld(page, 'Government scheme fee', 'scam_fake_govt_scheme_fee', 'No red flags found')
  await expect(page.getByRole('heading', { name: 'High risk', level: 1 })).toBeVisible()
  await expect(page.getByText('100 / 100', { exact: true })).toBeVisible()

  await pickWhileHeld(page, 'Emberlake HR Desk: lookalike', 'demo_emberlake_lookalike_bank', 'High risk')
  await expect(page.getByRole('heading', { name: 'High risk', level: 1 })).toBeVisible()
  await expect(page.getByText('95 / 100', { exact: true })).toBeVisible()
  await expect(page.getByText(/flagged in 5 reports/)).toBeVisible()
})

test('the old /dashboard address opens the placement cell', async ({ page }) => {
  await page.goto('/dashboard')
  await expect(page).toHaveURL(/\/placement-cell$/)
  await expect(page.getByRole('heading', { name: 'VIT Pune placement cell', level: 1 })).toBeVisible()
})
