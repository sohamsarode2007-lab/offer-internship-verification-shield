import { existsSync, readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { cleanup } from '@testing-library/react'
import App from './App'
import { CONSENT_TEXT, CONSENT_VERSION } from './consent'
import type { AnalyzeResponse, ReportableIndicator } from './api/types'
import * as api from './api/client'
import * as summaryCard from './summaryCard'
import styles from './App.module.css'

vi.mock('./api/client', async importOriginal => {
  const actual = await importOriginal<typeof import('./api/client')>()
  return { ...actual, analyze: vi.fn(), submitReport: vi.fn(), withdrawReport: vi.fn(), submitDispute: vi.fn(), verifyDispute: vi.fn(), loadDashboard: vi.fn(), loadConfig: vi.fn(), loadSources: vi.fn() }
})

const indicators: ReportableIndicator[] = [
  { id: 'upi:one', indicator_type: 'upi', masked: 'rky.ver•••@ybl' },
  { id: 'phone:two', indicator_type: 'phone', masked: '+91 ••••••1234' },
]
function payload(overrides: Partial<AnalyzeResponse> = {}): AnalyzeResponse {
  return {
    overall_risk_score: 72, completeness_percentage: 80, checks: [], summary: 'Analysis completed.',
    risk_band: 'high risk', risk_factors: [], scoring_model: 'rule_based_v2', next_steps: [],
    complaint_summary: '', report_token: null, reportable_indicators: [], ...overrides,
  }
}
async function showResult(data: AnalyzeResponse) {
  vi.mocked(api.analyze).mockResolvedValueOnce(data)
  const user = userEvent.setup()
  render(<App />)
  await user.type(screen.getByLabelText('Paste offer text'), 'Test offer text')
  await user.click(screen.getByRole('button', { name: 'Check offer' }))
  return user
}
afterEach(cleanup)
beforeEach(() => { vi.clearAllMocks(); vi.mocked(api.loadConfig).mockResolvedValue({ link_lookups: false, web_lookup: false, cloud_vision_ocr: false }); window.history.replaceState({}, '', '/') })

describe('data sources panel', () => {
  const data = { scoring_model: 'rule_based_v2', optional_lookups: { link_lookups: false, careers_page: true },
    sources: [{ id: 'company_registry', name: 'Company registry snapshot (local copy)', updated: '2026-08-01', age_days: 112, status: 'stale' as const, detail: 'Source label MCA_CSV.' },
              { id: 'employer_advisories', name: 'Employer fraud advisories (read by hand)', updated: null, age_days: null, status: 'unknown' as const, detail: '0 employers.' }],
    request_budgets: [{ id: 'web_risk', status: 'available' as const }] }
  it('shows each source with its age and status, never calling an undated one fresh', async () => {
    window.history.replaceState({}, '', '/how-it-works')
    vi.mocked(api.loadSources).mockResolvedValueOnce(data)
    render(<App />)
    expect(await screen.findByText(/Out of date, refreshed 2026-08-01 \(112 days ago\)/)).toBeTruthy()
    expect(screen.getByText(/Date unknown/)).toBeTruthy()
    expect(screen.getByText(/1 optional online lookup is switched on/)).toBeTruthy()
    expect(screen.getByText(/web risk lookup is available/)).toBeTruthy()
    expect(screen.queryByText(/3000/)).toBeNull()
  })
  it('says so when the details cannot be loaded', async () => {
    window.history.replaceState({}, '', '/how-it-works')
    vi.mocked(api.loadSources).mockRejectedValueOnce(new Error('x'))
    render(<App />)
    expect(await screen.findByText(/could not be loaded right now/)).toBeTruthy()
  })
})

describe('how it works wording', () => {
  it('calls uploaded email authentication unverified and the registry a local, possibly old copy', async () => {
    window.history.replaceState({}, '', '/how-it-works')
    vi.mocked(api.loadSources).mockRejectedValueOnce(new Error('x'))
    render(<App />)
    expect(await screen.findByText(/unverified claims: a recorded “pass” is never counted as proof/)).toBeTruthy()
    expect(screen.getByText(/not a live registry, and it can be out of date/)).toBeTruthy()
    expect(screen.queryByText(/verifies sender authentication/)).toBeNull()
  })
})

describe('link lookup consent', () => {
  async function home(enabled: boolean) {
    vi.mocked(api.loadConfig).mockResolvedValue({ link_lookups: enabled, web_lookup: false, cloud_vision_ocr: false })
    vi.mocked(api.analyze).mockResolvedValue(payload())
    const user = userEvent.setup()
    render(<App />)
    await user.type(screen.getByLabelText('Paste offer text'), 'Offer https://x.example/a')
    return user
  }
  it('discloses the web search transfer when only web search is available', async () => {
    vi.mocked(api.loadConfig).mockResolvedValue({ link_lookups: false, web_lookup: true, cloud_vision_ocr: false })
    vi.mocked(api.analyze).mockResolvedValue(payload())
    const user = userEvent.setup()
    render(<App />)
    await user.type(screen.getByLabelText('Paste offer text'), 'Offer text')
    const box = await screen.findByRole('checkbox')
    expect((box as HTMLInputElement).checked).toBe(true)
    expect(screen.getByText(/search the web about the sender/)).toBeInTheDocument()
    expect(screen.getByText(/Tavily/)).toBeInTheDocument()
    expect(screen.queryByText(/Google Web Risk/)).toBeNull()
    await user.click(box)
    await user.click(screen.getByRole('button', { name: 'Check offer' }))
    expect(vi.mocked(api.analyze)).toHaveBeenCalledWith('Offer text', null, false, false)
  })
  it('shows no consent box when the server has the feature off', async () => {
    await home(false)
    expect(screen.queryByRole('checkbox')).toBeNull()
  })
  it('is checked by default and sends the flag', async () => {
    const user = await home(true)
    const box = await screen.findByRole('checkbox')
    expect((box as HTMLInputElement).checked).toBe(true)
    await user.click(screen.getByRole('button', { name: 'Check offer' }))
    expect(vi.mocked(api.analyze)).toHaveBeenCalledWith('Offer https://x.example/a', null, true, false)
  })
  it('sends nothing extra after the person unticks the box', async () => {
    const user = await home(true)
    await user.click(await screen.findByRole('checkbox'))
    await user.click(screen.getByRole('button', { name: 'Check offer' }))
    expect(vi.mocked(api.analyze)).toHaveBeenCalledWith('Offer https://x.example/a', null, false, false)
  })
})

describe('Cloud Vision OCR consent', () => {
  it('prechecks Cloud Vision consent for image uploads and sends it when selected', async () => {
    vi.mocked(api.loadConfig).mockResolvedValue({ link_lookups: false, web_lookup: false, cloud_vision_ocr: true })
    vi.mocked(api.analyze).mockResolvedValue(payload())
    const user = userEvent.setup()
    render(<App />)
    await user.upload(screen.getByLabelText(/Choose up to 5 files/), new File(['image'], 'offer.png', { type: 'image/png' }))
    const box = await screen.findByRole('checkbox')
    expect((box as HTMLInputElement).checked).toBe(true)
    expect(screen.getByText(/Google Cloud Vision/)).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Check offer' }))
    expect(vi.mocked(api.analyze)).toHaveBeenCalledWith('', expect.any(File), false, true)
  })

  it('prechecks Cloud Vision consent again when the selected file changes', async () => {
    vi.mocked(api.loadConfig).mockResolvedValue({ link_lookups: false, web_lookup: false, cloud_vision_ocr: true })
    vi.mocked(api.analyze).mockResolvedValue(payload())
    const user = userEvent.setup()
    render(<App />)
    const picker = screen.getByLabelText(/Choose up to 5 files/)
    await user.upload(picker, new File(['first'], 'first.png', { type: 'image/png' }))
    const consent = await screen.findByRole('checkbox')
    expect((consent as HTMLInputElement).checked).toBe(true)
    await user.click(consent)
    expect((consent as HTMLInputElement).checked).toBe(false)
    await user.upload(picker, new File(['second'], 'second.png', { type: 'image/png' }))
    expect((consent as HTMLInputElement).checked).toBe(true)
  })
})

describe('analysis result', () => {
  it('shows an error if the visual summary cannot be downloaded', async () => {
    vi.spyOn(summaryCard, 'downloadSummaryCard').mockRejectedValueOnce(new Error('render failed'))
    const user = await showResult(payload())
    await user.click(screen.getByRole('button', { name: 'Download visual summary' }))
    expect(await screen.findByRole('alert')).toHaveTextContent(/Could not create the image/)
  })
  it.each([
    { band: 'high risk', title: 'High risk', className: styles.highRisk },
    { band: 'insufficient evidence, verify manually', title: 'Insufficient evidence', className: styles.manual },
    { band: 'likely legitimate', title: 'No red flags found', className: styles.likely },
  ])('renders the verdict plate in sentence case ($title)', async ({ band, title, className }) => {
    await showResult(payload({ risk_band: band }))
    const heading = screen.getByRole('heading', { name: title })
    expect(heading.parentElement).toHaveClass(className)
    expect(screen.getByText('72', { exact: true })).toBeInTheDocument()
    expect(screen.queryByRole('heading', { name: band })).not.toBeInTheDocument()
  })

  it('shows "Verify manually before you proceed" under an insufficient-evidence verdict', async () => {
    await showResult(payload({ risk_band: 'insufficient evidence, verify manually' }))
    const plate = screen.getByRole('heading', { name: 'Insufficient evidence' }).parentElement!
    expect(within(plate).getByText('Verify manually before you proceed')).toHaveClass(styles.verdictSubline)
  })

  it.each([
    { band: 'high risk', shown: true },
    { band: 'insufficient evidence, verify manually', shown: true },
    { band: 'likely legitimate', shown: false },
  ])('offers "Share a suspected scam" only for high risk or insufficient evidence ($band)', async ({ band, shown }) => {
    await showResult(payload({ risk_band: band, report_token: 'signed-report-token-is-long-enough', reportable_indicators: indicators }))
    expect(Boolean(screen.queryByRole('button', { name: 'Share a suspected scam' }))).toBe(shown)
  })

  it('lists plain-language reasons with the score impact in a right-aligned column', async () => {
    await showResult(payload({ risk_band: 'insufficient evidence, verify manually', reasons: [
      { text: 'The company is listed as struck off in the company register', impact: '+25' },
      { text: "The company's email domain exists and can receive email", impact: '−10' },
      { text: "We couldn't verify this company's registration, so we can't call it legitimate yet.", impact: '+16' },
    ] }))
    const why = screen.getByRole('table', { name: 'Why' })
    const rows = within(why).getAllByRole('row').slice(1)
    expect(rows).toHaveLength(3)
    expect(within(rows[2]).getByText("We couldn't verify this company's registration, so we can't call it legitimate yet.")).toBeInTheDocument()
    const impact = within(rows[0]).getByText('+25')
    expect(impact).toHaveClass(styles.impact)
    const css = readFileSync(resolve(__dirname, 'App.module.css'), 'utf8')
    expect(css).toMatch(/\.whyTable td\.impact \{[^}]*text-align: right/)
    for (const engineWord of ['offset', 'score floor', "'likely legitimate'"]) expect(why.textContent).not.toContain(engineWord)
  })

  it('copies a concise result summary and returns its label after two seconds', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    try {
      vi.mocked(api.analyze).mockResolvedValueOnce(payload({ risk_factors: ['Payment demand found', 'Free email domain', 'No registration number', 'Fourth factor'] }))
      const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime })
      render(<App />)
      await user.type(screen.getByLabelText('Paste offer text'), 'Test offer text')
      await user.click(screen.getByRole('button', { name: 'Check offer' }))
      await user.click(await screen.findByRole('button', { name: 'Copy result summary' }))
      expect(await screen.findByRole('button', { name: 'Summary copied' })).toBeInTheDocument()
      expect(await navigator.clipboard.readText()).toBe('Offer check: High risk\nScore: 72/100\nInformation completeness: 80%\nAutomated triage only; this is not proof that an offer is genuine or fake.')
      vi.advanceTimersByTime(2100)
      expect(await screen.findByRole('button', { name: 'Copy result summary' })).toBeInTheDocument()
    } finally { vi.useRealTimers() }
  })

  it('does not call the absence of community reports a pass', async () => {
    await showResult(payload({ checks: [
      { check_name: 'community_reports', status: 'pass', details: 'No matching reports.' },
      { check_name: 'payment_detection', status: 'pass', details: 'No payment demand found.' },
    ] }))
    const ledger = screen.getByRole('table', { name: 'Evidence' })
    expect(within(ledger).getByText('No matching reports')).toBeInTheDocument()
    expect(within(ledger).getAllByText('Passed')).toHaveLength(1)
  })

  it('renders ledger names, status glyphs and details in API order', async () => {
    await showResult(payload({ checks: [
      { check_name: 'sender_authentication', status: 'pass', details: 'DMARC and aligned DKIM passed.' },
      { check_name: 'payment_detection', status: 'fail', details: 'Payment demand detected.' },
      { check_name: 'community_reports', status: 'insufficient_information', details: 'No matching reports.' },
      { check_name: 'domain_verification', status: 'not_applicable' },
    ] }))
    const ledger = screen.getByRole('table', { name: 'Evidence' })
    expect(within(ledger).getByText('Who sent it')).toBeInTheDocument()
    expect(within(ledger).getByText('Passed')).toBeInTheDocument()
    expect(within(ledger).getByText('✕')).toBeInTheDocument()
    expect(within(ledger).getByText('Not enough information')).toBeInTheDocument()
    expect(within(ledger).getByText('Not applicable')).toBeInTheDocument()
    await userEvent.click(within(ledger).getAllByText('Details')[0])
    expect(within(ledger).getByText('DMARC and aligned DKIM passed.')).toBeInTheDocument()
  })

  it('shows the checked company name under the verdict plate, in steel', async () => {
    await showResult(payload({ risk_band: 'likely legitimate', company_name: 'Quillmere Software Private Limited' }))
    const line = screen.getByText('Checked: Quillmere Software Private Limited')
    expect(line).toHaveClass(styles.checkedCompany)
    const plate = screen.getByRole('heading', { name: 'No red flags found' }).parentElement!
    expect(plate.nextElementSibling).toBe(line)
    const css = readFileSync(resolve(__dirname, 'App.module.css'), 'utf8')
    expect(css).toMatch(/\.checkedCompany \{[^}]*color: var\(--steel\)/)
  })

  it('does not headline a likely-legitimate result as legitimate, says it is not proof and points to the employer’s own website', async () => {
    await showResult(payload({ risk_band: 'likely legitimate' }))
    expect(screen.getByText('No red flags found')).toBeInTheDocument()
    expect(screen.queryByText('Likely legitimate')).toBeNull()
    expect(screen.getByText(/Not proof: a copied registration number.*Confirm through the employer’s own website/)).toBeInTheDocument()
  })

  it.each([null, undefined, '', '   '])('hides the company line when no name was extracted (%j)', async name => {
    await showResult(payload({ company_name: name as string | null | undefined }))
    expect(screen.queryByText(/^Checked:/)).not.toBeInTheDocument()
  })

  it.each(['high risk', 'insufficient evidence, verify manually'])('links to the national cyber crime portal for %s', async band => {
    await showResult(payload({ risk_band: band, next_steps: ['Use the safety steps below.'], safety_actions: [
      { id: 'report', title: 'If you have lost money or shared details', urgent: true,
        steps: ['Contact your bank immediately.'], helpline: '1930', url: 'https://cybercrime.gov.in/' },
    ] }))
    const link = screen.getByRole('link', { name: 'National Cyber Crime Reporting Portal' })
    expect(link).toHaveAttribute('href', 'https://cybercrime.gov.in/')
    expect(link).toHaveAttribute('rel', 'noopener noreferrer')
  })

  it('does not show the portal link for a likely legitimate result', async () => {
    await showResult(payload({ risk_band: 'likely legitimate', next_steps: ['Confirm the sender independently.'] }))
    expect(screen.queryByRole('link', { name: 'National Cyber Crime Reporting Portal' })).not.toBeInTheDocument()
  })

  it('renders matched safety actions with urgent styling and recovery links', async () => {
    await showResult(payload({ safety_actions: [
      { id: 'payment', title: 'Do not pay', urgent: true, steps: ['Do not pay a fee.'] },
      { id: 'report', title: 'If you have lost money or shared details', urgent: true,
        steps: ['Contact your bank or payment app immediately.'], helpline: '1930', url: 'https://cybercrime.gov.in/' },
    ] }))
    const section = screen.getByRole('region', { name: 'Safety steps' })
    expect(within(section).getByText('Important: Do not pay')).toBeInTheDocument()
    expect(within(section).getByRole('link', { name: 'Call 1930' })).toHaveAttribute('href', 'tel:1930')
    expect(within(section).getByRole('link', { name: 'National Cyber Crime Reporting Portal' })).toHaveAttribute('href', 'https://cybercrime.gov.in/')
    expect(within(section).getByText('Contact your bank or payment app immediately.')).toBeInTheDocument()
    expect(section.querySelector('ul')).toHaveClass(styles.safetyCards)
  })

  it('hides Why, complaint summary and report controls when their fields are absent', async () => {
    await showResult(payload({ risk_band: null, risk_factors: [], next_steps: [], complaint_summary: '', report_token: null }))
    expect(screen.queryByRole('heading', { name: 'Why' })).not.toBeInTheDocument()
    expect(screen.queryByText('/ 100')).not.toBeInTheDocument()
    expect(screen.queryByRole('heading', { name: 'Report it to the police' })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Share a suspected scam' })).not.toBeInTheDocument()
  })
})

describe('interface errors', () => {
  it.each([
    [413, 'This file is over 10 MB. Upload a smaller file or paste the text instead.'],
    [415, 'This file type isn’t supported. Use PDF, PNG, JPG or .eml.'],
    [422, "We couldn't read any text in this file. Try a clearer image or paste the text."],
    [429, 'Too many checks in a minute. Wait a moment and try again.'],
    [0, "The server can't be reached. Check your connection and try again."],
  ])('shows the mapped message for status %s', async (status, message) => {
    vi.mocked(api.analyze).mockRejectedValueOnce(new api.ApiError(status, message))
    const user = userEvent.setup(); render(<App />)
    await user.type(screen.getByLabelText('Paste offer text'), 'Offer text')
    await user.click(screen.getByRole('button', { name: 'Check offer' }))
    expect(await screen.findByRole('alert')).toHaveTextContent(message)
  })
})

describe('VIT Pune placement cell page', () => {
  const BANNER = 'Demo data: the reports on this page are simulated for the VIT Pune pilot. They are not real student reports.'
  const dashboardData = {
    institution: 'VIT Pune', simulated: false, sender_threshold: 3, weeks: ['2026-W46'], by_week_band: [], by_week_category: [],
    category_summary: [
      { category: 'registration_fee', total: 61, last_4_weeks: 28, previous_8_weeks: 33, trend: 'Rising' },
      { category: 'sender_spoofing', total: '<5', last_4_weeks: '<5', previous_8_weeks: '<5', trend: null },
    ],
    top_senders: [
      { indicator: 'pl•••@gmail.com', indicator_type: 'email', reports: 12, first_week: '2026-W36', last_week: '2026-W46', most_common_category: 'free_mailbox_impersonation', dispute_status: null, simulated: false },
      { indicator: 'brightpath-hiring.example', indicator_type: 'domain', reports: 4, first_week: '2026-W40', last_week: '2026-W44', most_common_category: 'registration_fee', dispute_status: 'disputed by the company, under review', simulated: false },
    ],
  }
  const simulatedData = {
    ...dashboardData, simulated: true,
    top_senders: [
      { indicator: 'careerd•••@ybl', indicator_type: 'upi', reports: 6, first_week: '2026-W40', last_week: '2026-W46', most_common_category: 'security_deposit', dispute_status: null, simulated: true },
      { indicator: 'real•••@scam.example', indicator_type: 'email', reports: 3, first_week: '2026-W45', last_week: '2026-W46', most_common_category: 'registration_fee', dispute_status: null, simulated: false },
    ],
  }
  it('loads without a key and shows the senders table above the chart', async () => {
    vi.mocked(api.loadDashboard).mockResolvedValueOnce(structuredClone(dashboardData) as never)
    window.history.replaceState({}, '', '/placement-cell')
    render(<App />)
    expect(await screen.findByRole('heading', { name: 'VIT Pune placement cell', level: 1 })).toBeInTheDocument()
    expect(screen.queryByLabelText(/API key/i)).not.toBeInTheDocument()
    const senders = await screen.findByRole('heading', { name: 'Senders targeting VIT Pune students' })
    const chart = screen.getByRole('heading', { name: 'Results by week' })
    expect(senders.compareDocumentPosition(chart) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
    expect(screen.getByText(/Shown only after 3 or more separate reports name the same sender, made on at least two different days\./)).toBeInTheDocument()
    const table = screen.getByRole('table', { name: 'Senders targeting VIT Pune students' })
    expect(within(table).getByText('pl•••@gmail.com')).toBeInTheDocument()
    expect(within(table).getByText('Flagged in 12 reports from VIT Pune students')).toBeInTheDocument()
    expect(within(table).getByText('Flagged in 4 reports from VIT Pune students')).toBeInTheDocument()
    expect(within(table).getByText('Disputed by the company, under review')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Export warning list' })).toHaveAttribute('href', expect.stringContaining('/placement-cell/senders.csv'))
    expect(vi.mocked(api.loadDashboard)).toHaveBeenCalledWith()
  })
  it('shows no demo banner or Simulated tag when the data is not simulated', async () => {
    vi.mocked(api.loadDashboard).mockResolvedValueOnce(structuredClone(dashboardData) as never)
    window.history.replaceState({}, '', '/placement-cell')
    render(<App />)
    await screen.findByRole('table', { name: 'Senders targeting VIT Pune students' })
    expect(screen.queryByText(BANNER)).not.toBeInTheDocument()
    expect(screen.queryByText('Simulated')).not.toBeInTheDocument()
  })
  it('shows the demo banner above the page and tags only simulated rows', async () => {
    vi.mocked(api.loadDashboard).mockResolvedValueOnce(structuredClone(simulatedData) as never)
    window.history.replaceState({}, '', '/placement-cell')
    render(<App />)
    const banner = await screen.findByText(BANNER)
    const title = screen.getByRole('heading', { name: 'VIT Pune placement cell', level: 1 })
    expect(banner.compareDocumentPosition(title) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
    const table = screen.getByRole('table', { name: 'Senders targeting VIT Pune students' })
    const [, simulatedRow, realRow] = within(table).getAllByRole('row')
    expect(within(simulatedRow).getByText('Simulated')).toBeInTheDocument()
    expect(within(simulatedRow).getByText('Flagged in 6 reports from VIT Pune students')).toBeInTheDocument()
    expect(within(realRow).queryByText('Simulated')).not.toBeInTheDocument()
  })
  it('redirects the old /dashboard address to /placement-cell', async () => {
    vi.mocked(api.loadDashboard).mockResolvedValueOnce(structuredClone(dashboardData) as never)
    window.history.replaceState({}, '', '/dashboard')
    render(<App />)
    expect(await screen.findByRole('heading', { name: 'VIT Pune placement cell', level: 1 })).toBeInTheDocument()
    expect(window.location.pathname).toBe('/placement-cell')
  })
  it('shows one row per category with totals and a trend word instead of a week grid', async () => {
    vi.mocked(api.loadDashboard).mockResolvedValueOnce(structuredClone(dashboardData) as never)
    window.history.replaceState({}, '', '/placement-cell')
    render(<App />)
    const table = await screen.findByRole('table', { name: 'Scam categories' })
    const headers = within(table).getAllByRole('columnheader').map(h => h.textContent)
    expect(headers).toEqual(['Category', '12 weeks', 'Last 4 weeks', 'Previous 8 weeks', 'Trend'])
    const [, reg, spoof] = within(table).getAllByRole('row')
    expect(within(reg).getByRole('rowheader')).toHaveTextContent('Registration fee')
    expect(reg).toHaveTextContent('61'); expect(reg).toHaveTextContent('Rising')
    expect(within(spoof).getAllByText('<5')).toHaveLength(3)
    expect(within(spoof).getByText('—')).toBeInTheDocument()
    expect(screen.queryByRole('table', { name: 'Scam categories by week' })).not.toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Export weekly data' })).toHaveAttribute('href', expect.stringContaining('/placement-cell/weekly.csv'))
  })
  it('names the page "Placement cell" in the navigation and has no college-code field', () => {
    render(<App />)
    const nav = screen.getByRole('navigation', { name: 'Main navigation' })
    expect(within(nav).getByRole('link', { name: 'Placement cell' })).toHaveAttribute('href', '/placement-cell')
    expect(screen.queryByLabelText(/college/i)).not.toBeInTheDocument()
  })
})

describe('flagged-by-students warning on the result', () => {
  const warning = 'This UPI ID (careerd•••@ybl) has been flagged in 6 reports from VIT Pune students (simulated demo data).'
  it('shows the community_reports details directly under the check, with a warning glyph, when it fails', async () => {
    await showResult(payload({ checks: [
      { check_name: 'payment_detection', status: 'fail', details: 'Payment demand: security deposit.' },
      { check_name: 'community_reports', status: 'fail', score: 25, details: warning },
    ] }))
    const text = await screen.findByText(warning)
    expect(text.closest('details')).toBeNull()                           // not hidden behind "Details"
    expect(text.closest('p')).toHaveTextContent('⚠')
    const row = text.closest('tr')!
    expect(within(row).getByRole('rowheader')).toHaveTextContent('Reports from other job seekers')
    expect(screen.getByText('Payment demand: security deposit.').closest('details')).not.toBeNull()   // other checks unchanged
  })
  it('keeps a passing community check behind Details', async () => {
    await showResult(payload({ checks: [
      { check_name: 'community_reports', status: 'pass', score: 0, details: 'No matching community scam reports were found.' },
    ] }))
    const text = await screen.findByText('No matching community scam reports were found.', { selector: 'p' })
    expect(text.closest('details')).not.toBeNull()
    expect(screen.queryByText('⚠')).not.toBeInTheDocument()
  })
})

describe('community report consent', () => {
  it('matches the version 5 text in the privacy design', () => {
    const path = [resolve(process.cwd(), '../docs/PRIVACY_DESIGN.md'), resolve(process.cwd(), 'docs/PRIVACY_DESIGN.md')].find(existsSync)!
    const doc = readFileSync(path, 'utf8')
    const quote = doc.match(/> Share these details[\s\S]*?so it can warn other students\./)?.[0]
    expect(quote).toBeTruthy()
    expect(quote!.split('\n').map(line => line.replace(/^>\s?/, '').trim()).join(' ').replace(/\s+/g, ' ')).toBe(CONSENT_TEXT)
    expect(CONSENT_VERSION).toBe(5)
    expect(doc).toContain('version `5`')
    expect(CONSENT_TEXT.endsWith("The VIT Pune placement cell page will show these details in masked form so it can warn other students.")).toBe(true)
  })

  it('allows a wording-only report when every detail is unticked', async () => {
    vi.mocked(api.submitReport).mockResolvedValueOnce({ status: 'reported', withdrawal_code: 'wording-only-code-1234567890' })
    const user = await showResult(payload({ report_token: 'signed-report-token-is-long-enough', reportable_indicators: indicators }))
    await user.click(screen.getByRole('button', { name: 'Share a suspected scam' }))
    for (const box of screen.getAllByRole('checkbox')) await user.click(box)
    await user.click(screen.getByRole('button', { name: 'Continue' }))
    expect(screen.getByRole('button', { name: 'Report scam' })).toBeDisabled()
    await user.click(screen.getByLabelText(CONSENT_TEXT))
    await user.click(screen.getByRole('button', { name: 'Report scam' }))
    expect(await screen.findByText('wording-only-code-1234567890')).toBeInTheDocument()
    expect(vi.mocked(api.submitReport)).toHaveBeenCalledWith(expect.objectContaining({ selected_indicators: [] }))
  })

  it('allows deselection, requires consent and does not store the withdrawal code', async () => {
    vi.mocked(api.submitReport).mockResolvedValueOnce({ status: 'reported', withdrawal_code: 'once-only-secret-code-123456' })
    const user = await showResult(payload({ report_token: 'signed-report-token-is-long-enough', reportable_indicators: indicators }))
    await user.click(screen.getByRole('button', { name: 'Share a suspected scam' }))
    const firstIndicator = screen.getByRole('checkbox', { name: /Payment UPI ID/ })
    await user.click(firstIndicator)
    await user.click(screen.getByRole('button', { name: 'Continue' }))
    expect(screen.getByRole('button', { name: 'Report scam' })).toBeDisabled()
    await user.click(screen.getByLabelText(CONSENT_TEXT))
    expect(screen.getByRole('button', { name: 'Report scam' })).toBeEnabled()
    await user.click(screen.getByRole('button', { name: 'Report scam' }))
    expect(await screen.findByText('once-only-secret-code-123456')).toBeInTheDocument()
    expect(vi.mocked(api.submitReport)).toHaveBeenCalledWith(expect.objectContaining({ consent: true, consent_version: 5, selected_indicators: ['phone:two'] }))
    expect(localStorage.length).toBe(0)
    expect(sessionStorage.length).toBe(0)
  })
})

describe('add evidence and check again', () => {
  const hints = [{ id: 'company_identifiers', title: 'Add the company\'s registration details', why: 'A CIN can be compared.', how: 'Look in the footer.' }]

  it('shows hint cards only when the server returned hints', async () => {
    await showResult(payload({ evidence_hints: [] }))
    expect(screen.queryByText('Make this check stronger')).toBeNull()
    cleanup()
    await showResult(payload({ evidence_hints: hints }))
    expect(await screen.findByText('Make this check stronger')).toBeTruthy()
    expect(screen.getByText(/registration details/)).toBeTruthy()
  })

  it('sends the earlier text together with the new text, then shows the new result', async () => {
    const user = await showResult(payload({ evidence_hints: hints, overall_risk_score: 40 }))
    vi.mocked(api.analyze).mockResolvedValueOnce(payload({ evidence_hints: [], overall_risk_score: 5, risk_band: 'likely legitimate' }))
    await user.type(await screen.findByLabelText('More details to add'), 'CIN: U74999DL2016PTC298345')
    await user.click(screen.getByRole('button', { name: 'Check again with this' }))
    const [text, file] = vi.mocked(api.analyze).mock.calls[1]
    expect(text).toBe('Test offer text\n\nCIN: U74999DL2016PTC298345')
    expect(file).toBeNull()
    expect(await screen.findByText('No red flags found')).toBeTruthy()
  })

  it('clears the add-evidence box after a successful re-check when hints remain', async () => {
    const user = await showResult(payload({ evidence_hints: hints, overall_risk_score: 40 }))
    vi.mocked(api.analyze).mockResolvedValueOnce(payload({ evidence_hints: hints, overall_risk_score: 35 }))
    const box = await screen.findByLabelText('More details to add') as HTMLTextAreaElement
    await user.type(box, 'CIN: U74999DL2016PTC298345')
    await user.click(screen.getByRole('button', { name: 'Check again with this' }))
    await waitFor(() => expect(box.value).toBe(''))
  })

  it('asks for something to add instead of sending an empty re-check', async () => {
    const user = await showResult(payload({ evidence_hints: hints }))
    await user.click(await screen.findByRole('button', { name: 'Check again with this' }))
    expect((await screen.findByRole('alert')).textContent).toMatch(/Add more details or a file first/)
    expect(vi.mocked(api.analyze)).toHaveBeenCalledTimes(1)
  })

  it('has no manual website or registration fields on the result page', async () => {
    await showResult(payload({ evidence_hints: hints }))
    expect(screen.queryByLabelText('Company website or email domain')).toBeNull()
    expect(screen.queryByLabelText('Company CIN or GSTIN')).toBeNull()
  })

  describe('confirming what OCR read', () => {
    const needsConfirmation = { status: 'needs_confirmation' as const, ocr_conflicts: [{ field: 'domain' as const, candidates: ['visp.example', 'vispl.example'] }] }
    async function reachConfirmation(first: unknown = needsConfirmation) {
      vi.mocked(api.analyze).mockResolvedValueOnce(first as never)
      const user = userEvent.setup()
      render(<App />)
      await user.type(screen.getByLabelText('Paste offer text'), 'Test offer text')
      await user.click(screen.getByRole('button', { name: 'Check offer' }))
      await screen.findByRole('heading', { name: 'Confirm what we read' })
      return user
    }

    it('shows the values OCR read, runs no result yet, and waits for a choice', async () => {
      await reachConfirmation()
      expect(screen.getByRole('radio', { name: 'visp.example' })).toBeTruthy()
      expect(screen.getByRole('radio', { name: 'vispl.example' })).toBeTruthy()
      expect(screen.getByRole('button', { name: 'Confirm and check' })).toBeDisabled()
      expect(screen.queryByRole('heading', { name: 'High risk' })).toBeNull()
    })

    it('sends the chosen value and then shows the result', async () => {
      const user = await reachConfirmation()
      vi.mocked(api.analyze).mockResolvedValueOnce(payload())
      await user.click(screen.getByRole('radio', { name: 'vispl.example' }))
      await user.click(screen.getByRole('button', { name: 'Confirm and check' }))
      expect(await screen.findByRole('heading', { name: 'High risk' })).toBeTruthy()
      expect(vi.mocked(api.analyze).mock.calls[1][4]).toEqual({ domain: 'vispl.example', registration: undefined })
    })

    it('lets the person type the printed value instead', async () => {
      const user = await reachConfirmation()
      vi.mocked(api.analyze).mockResolvedValueOnce(payload())
      await user.click(screen.getByRole('radio', { name: 'Something else' }))
      expect(screen.getByRole('button', { name: 'Confirm and check' })).toBeDisabled()
      await user.type(screen.getByLabelText(/Type the website or email domain/), 'vispl.example')
      await user.click(screen.getByRole('button', { name: 'Confirm and check' }))
      await screen.findByRole('heading', { name: 'High risk' })
      expect(vi.mocked(api.analyze).mock.calls[1][4]).toEqual({ domain: 'vispl.example', registration: undefined })
    })

    it('asks about each disputed field and sends both answers', async () => {
      const user = await reachConfirmation({ status: 'needs_confirmation', ocr_conflicts: [
        { field: 'domain', candidates: ['visp.example', 'vispl.example'] },
        { field: 'registration', candidates: ['U00000ZZ2020PTC000000'] }] })
      vi.mocked(api.analyze).mockResolvedValueOnce(payload())
      await user.click(screen.getByRole('radio', { name: 'visp.example' }))
      expect(screen.getByRole('button', { name: 'Confirm and check' })).toBeDisabled()
      await user.click(screen.getByRole('radio', { name: 'U00000ZZ2020PTC000000' }))
      await user.click(screen.getByRole('button', { name: 'Confirm and check' }))
      await screen.findByRole('heading', { name: 'High risk' })
      expect(vi.mocked(api.analyze).mock.calls[1][4]).toEqual({ domain: 'visp.example', registration: 'U00000ZZ2020PTC000000' })
    })

    it('can skip the disputed values', async () => {
      const user = await reachConfirmation()
      vi.mocked(api.analyze).mockResolvedValueOnce(payload())
      await user.click(screen.getByRole('button', { name: 'Skip these and check anyway' }))
      await screen.findByRole('heading', { name: 'High risk' })
      expect(vi.mocked(api.analyze).mock.calls[1][4]).toEqual({ skip: true })
    })

    it('goes back to the form with what was entered', async () => {
      const user = await reachConfirmation()
      await user.click(screen.getByRole('button', { name: 'Back' }))
      expect((screen.getByLabelText('Paste offer text') as HTMLTextAreaElement).value).toBe('Test offer text')
    })

    it('shows a server complaint about a typed value without leaving the screen', async () => {
      const user = await reachConfirmation()
      vi.mocked(api.analyze).mockRejectedValueOnce(new Error('Enter a website domain such as company.example.'))
      await user.click(screen.getByRole('radio', { name: 'Something else' }))
      await user.type(screen.getByLabelText(/Type the website or email domain/), 'not a domain')
      await user.click(screen.getByRole('button', { name: 'Confirm and check' }))
      expect((await screen.findByRole('alert')).textContent).toMatch(/Enter a website domain/)
      expect(screen.getByRole('heading', { name: 'Confirm what we read' })).toBeTruthy()
    })

    it('returns to the earlier result when a re-check needs confirmation and the person goes back', async () => {
      const user = await showResult(payload({ evidence_hints: hints }))
      vi.mocked(api.analyze).mockResolvedValueOnce(needsConfirmation)
      await user.type(screen.getByLabelText('More details to add'), 'More text')
      await user.click(screen.getByRole('button', { name: 'Check again with this' }))
      await user.click(await screen.findByRole('button', { name: 'Back' }))
      expect(await screen.findByRole('heading', { name: 'High risk' })).toBeTruthy()
    })
  })

  describe('self checks', () => {
    const check = { id: 'udyam', title: 'Check this Udyam number yourself', number: 'UDYAM-MH-12-1234567',
      url: 'https://udyamregistration.gov.in/Udyam_Verify.aspx', why: 'We have not verified it.', steps: ['Open the page.', 'Type the captcha.'], caution: 'A match shows the number exists.' }
    it('shows nothing when there are no self checks', async () => {
      await showResult(payload({ self_checks: [] }))
      expect(screen.queryByRole('heading', { name: 'Check it yourself' })).toBeNull()
    })
    it('shows the number, the steps and a safe link to the official page', async () => {
      await showResult(payload({ self_checks: [check] }))
      expect(screen.getByText('UDYAM-MH-12-1234567')).toBeTruthy()
      const link = screen.getByRole('link', { name: 'Open the Udyam verification page' })
      expect(link.getAttribute('href')).toBe(check.url)
      expect(link.getAttribute('rel')).toContain('noopener')
      expect(screen.getByText('Type the captcha.')).toBeTruthy()
    })
  })

  describe('safety actions', () => {
    const report = { id: 'report', title: 'If you have lost money or shared details', steps: ['Contact your bank immediately.'], urgent: true, helpline: '1930', url: 'https://cybercrime.gov.in/' }
    it('shows nothing when there are no safety actions', async () => {
      await showResult(payload({ safety_actions: [] }))
      expect(screen.queryByRole('heading', { name: 'Protect yourself now' })).toBeNull()
    })
    it('shows the steps, a call link and the portal link', async () => {
      await showResult(payload({ safety_actions: [report] }))
      expect(screen.getByText('Contact your bank immediately.')).toBeTruthy()
      expect(screen.getByRole('link', { name: 'Call 1930' }).getAttribute('href')).toBe('tel:1930')
      const portal = screen.getAllByRole('link', { name: 'National Cyber Crime Reporting Portal' }).find(l => l.closest('[aria-label="Safety steps"]'))
      expect(portal?.getAttribute('href')).toBe('https://cybercrime.gov.in/')
      expect(portal?.getAttribute('rel')).toContain('noopener')
      expect(screen.getAllByRole('link', { name: 'National Cyber Crime Reporting Portal' })).toHaveLength(1)
    })
  })

  describe('full report download', () => {
    it('offers a download button and builds the file in the browser', async () => {
      const create = vi.fn(() => 'blob:x'); const revoke = vi.fn()
      Object.assign(URL, { createObjectURL: create, revokeObjectURL: revoke })
      const click = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {})
      const user = await showResult(payload({}))
      await user.click(screen.getByRole('button', { name: 'Download full report' }))
      expect(create).toHaveBeenCalledTimes(1)
      expect(click).toHaveBeenCalled()
      expect(revoke).not.toHaveBeenCalled()      // revoking straight away cancels the download in Safari and Firefox
      await new Promise(resolve => setTimeout(resolve, 0))
      expect(revoke).not.toHaveBeenCalled()
      click.mockRestore()
    })
  })

  describe('evidence source line', () => {
    it('shows source, score effect and confidence for a check', async () => {
      await showResult(payload({
        checks: [{ check_name: 'domain_verification', status: 'fail', score: 100, details: 'bad' }],
        evidence_meta: [{ check_name: 'domain_verification', source: 'dns_lookup', affects: 'score', confidence: 'medium', freshness: 'live at check time', rule_version: 'rule_based_v2', checked_at: '2026-11-19T09:00:00Z' }],
      }))
      expect(screen.getByText(/Source: DNS lookup · affects the score · confidence: medium/)).toBeInTheDocument()
    })
    it('shows how fresh the data is and what the result does not establish', async () => {
      await showResult(payload({
        checks: [{ check_name: 'domain_verification', status: 'pass', score: 0, details: 'ok' }],
        evidence_meta: [{ check_name: 'domain_verification', source: 'dns_lookup', affects: 'score', confidence: 'medium', freshness: 'live at check time', limits: 'It does not show that the sender works for the company.', rule_version: 'rule_based_v2', checked_at: '2026-11-19T09:00:00Z' }],
      }))
      expect(screen.getByText(/Data: live at check time\. It does not show that the sender works for the company\./)).toBeInTheDocument()
    })
    it('says "not enough to tell" for an unknown check', async () => {
      await showResult(payload({
        checks: [{ check_name: 'gstin_verification', status: 'insufficient_information', score: null, details: 'none' }],
        evidence_meta: [{ check_name: 'gstin_verification', source: 'offer_text_and_local_registry_snapshot', affects: 'context', confidence: 'none', freshness: 'x', rule_version: 'rule_based_v2', checked_at: 'x' }],
      }))
      expect(screen.getByText(/no score effect · confidence: not enough to tell/)).toBeInTheDocument()
    })
  })
})


describe('dispute verification page', () => {
  it('posts the code from the fragment in a request body and removes it from the address bar', async () => {
    window.history.replaceState({}, '', '/verify-dispute#token=abcdefghijklmnopqrstuvwxyz')
    vi.mocked(api.verifyDispute).mockResolvedValueOnce({ status: 'domain_verified', message: 'Domain is suppressed while the dispute is under review.' })
    render(<App />)
    expect(vi.mocked(api.verifyDispute)).not.toHaveBeenCalled()       // nothing is sent until the person confirms
    await userEvent.click(screen.getByRole('button', { name: 'Confirm domain' }))
    expect(vi.mocked(api.verifyDispute)).toHaveBeenCalledWith('abcdefghijklmnopqrstuvwxyz')
    expect(await screen.findByText(/Domain is suppressed/)).toBeInTheDocument()
    expect(screen.queryByText(/needs the link from the verification email/)).toBeNull()
    expect(window.location.hash).toBe('')
  })
  it('asks for the email link when there is no code', () => {
    window.history.replaceState({}, '', '/verify-dispute')
    render(<App />)
    expect(screen.getByText(/needs the link from the verification email/)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Confirm domain' })).toBeNull()
  })
})

describe('upload and copy feedback', () => {
  it('states the .eml rule up front and warns when .eml is mixed with other files', async () => {
    const user = userEvent.setup(); render(<App />)
    expect(screen.getByText(/Choose up to 5 files \(PDF, image or .txt\), or one .eml/)).toBeInTheDocument()
    expect(screen.getByText(/a pass is never counted as proof/)).toBeInTheDocument()
    expect(screen.queryByText(/who actually sent it/)).toBeNull()
    await user.upload(screen.getByLabelText(/Choose up to 5 files/), [new File(['a'], 'a.eml'), new File(['b'], 'b.txt')])
    expect(await screen.findByText(/must be uploaded on its own/)).toBeInTheDocument()
  })
  it('says when more than 5 files were picked', async () => {
    const user = userEvent.setup(); render(<App />)
    await user.upload(screen.getByLabelText(/Choose up to 5 files/), Array.from({ length: 7 }, (_, i) => new File(['x'], `f${i}.txt`)))
    expect(await screen.findByText('Only the first 5 of 7 files were kept.')).toBeInTheDocument()
  })
  it('confirms a copy, and says so when copying is blocked', async () => {
    const user = userEvent.setup()
    await showResult(payload({ risk_band: 'High', complaint_summary: 'Summary text' }))
    const write = vi.fn().mockResolvedValueOnce(undefined).mockRejectedValueOnce(new Error('blocked'))
    Object.defineProperty(navigator, 'clipboard', { value: { writeText: write }, configurable: true })
    await user.click(screen.getByRole('button', { name: 'Copy summary' }))
    expect(await screen.findByRole('button', { name: 'Copied' })).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Copied' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Could not copy automatically')
  })
  it('shows copy feedback and error state when copying withdrawal code', async () => {
    vi.mocked(api.submitReport).mockResolvedValueOnce({ status: 'reported', withdrawal_code: 'withdraw-code-12345' })
    const user = await showResult(payload({ report_token: 'signed-report-token-is-long-enough', reportable_indicators: [] }))
    const write = vi.fn().mockResolvedValueOnce(undefined).mockRejectedValueOnce(new Error('blocked'))
    Object.defineProperty(navigator, 'clipboard', { value: { writeText: write }, configurable: true })
    await user.click(screen.getByRole('button', { name: 'Share a suspected scam' }))
    await user.click(screen.getByRole('button', { name: 'Continue' }))
    await user.click(screen.getByLabelText(CONSENT_TEXT))
    await user.click(screen.getByRole('button', { name: 'Report scam' }))
    await user.click(await screen.findByRole('button', { name: 'Copy code' }))
    expect(await screen.findByRole('button', { name: 'Copied' })).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Copied' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Could not copy automatically')
  })
  it('lets the dashboard be retried after a failed load', async () => {
    vi.mocked(api.loadDashboard).mockRejectedValueOnce(new Error('The dashboard could not be loaded.'))
      .mockResolvedValueOnce({ institution: 'VIT Pune', sender_threshold: 3, weeks: [], by_week_band: [], by_week_category: [], category_summary: [], top_senders: [] } as never)
    window.history.replaceState({}, '', '/dashboard')
    const user = userEvent.setup(); render(<App />)
    expect(await screen.findByRole('alert')).toHaveTextContent('could not be loaded')
    await user.click(screen.getByRole('button', { name: 'Try again' }))
    await waitFor(() => expect(screen.queryByRole('alert')).toBeNull())
    expect(vi.mocked(api.loadDashboard)).toHaveBeenCalledTimes(2)
  })
})

describe('employer confirmation message', () => {
  const employer_message = { title: 'Ask the company to confirm this offer', why: 'The surest check is to ask the employer directly.', steps: ['Find the company website yourself.'], subject: 'Please confirm an offer made in your company\'s name', body: 'Hello,\n\nI have received an offer that names Acme.', caution: 'A reply from the same address as the offer proves nothing.' }
  it('shows the message and copies subject and body together', async () => {
    const user = userEvent.setup()
    await showResult(payload({ employer_message }))
    const write = vi.fn().mockResolvedValue(undefined)
    Object.defineProperty(navigator, 'clipboard', { value: { writeText: write }, configurable: true })
    expect(screen.getByRole('heading', { name: 'Ask the company to confirm this offer' })).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Copy message' }))
    expect(write).toHaveBeenCalledWith(expect.stringContaining('Subject: Please confirm an offer'))
    expect(await screen.findByRole('button', { name: 'Copied' })).toBeInTheDocument()
  })
  it('is absent when the server sent none', async () => {
    await showResult(payload({ employer_message: null }))
    expect(screen.queryByRole('heading', { name: 'Ask the company to confirm this offer' })).toBeNull()
  })
})
