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

async function checkSample(page: Page, file: string) {
  const lf = (s: string) => s.replace(/\r\n/g, '\n').trim()
  const text = lf(await (await page.request.get(`/demo/${file}`)).text())
  expect(text).toBe(lf(readFileSync(path.join(root, 'fixtures', 'demo', file), 'utf8')))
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

const DEMO_LETTERS = [
  'legit_emberlake', 'demo_kothrud_gmail_small_firm', 'registry_struck_off_tarnwick', 'registry_cin_mismatch_halvorn',
  'demo_fake_iit_placement', 'demo_emberlake_lookalike_bank', 'scam_fake_govt_scheme_fee', 'scam_gmail_placement_desk',
  'demo_quillmere_genuine', 'scam_shared_upi_corvane', 'demo_telegram_task_job', 'legit_brightpath_young_startup',
  'registry_name_match_quillmere',
]

test('every demo letter is served at /demo/ exactly as in fixtures/demo', async ({ page }) => {
  const lf = (s: string) => s.replace(/\r\n/g, '\n').trim()
  for (const stem of DEMO_LETTERS) {
    const response = await page.request.get(`/demo/${stem}.txt`)
    expect(response.ok(), stem).toBe(true)
    expect(lf(await response.text()), stem).toBe(lf(readFileSync(path.join(root, 'fixtures', 'demo', `${stem}.txt`), 'utf8')))
  }
})

test('the old /dashboard address opens the placement cell', async ({ page }) => {
  await page.goto('/dashboard')
  await expect(page).toHaveURL(/\/placement-cell$/)
  await expect(page.getByRole('heading', { name: 'VIT Pune placement cell', level: 1 })).toBeVisible()
})
