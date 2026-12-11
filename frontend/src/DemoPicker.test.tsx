import { readdirSync, readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { act, cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { AnalyzeResponse } from './api/types'

vi.mock('./api/client', async importOriginal => {
  const actual = await importOriginal<typeof import('./api/client')>()
  return { ...actual, analyze: vi.fn(), loadConfig: vi.fn(), loadSources: vi.fn(), loadDashboard: vi.fn() }
})

const FIXTURES = resolve(__dirname, '../../fixtures/demo')
const fixture = (stem: string) => readFileSync(resolve(FIXTURES, `${stem}.txt`), 'utf8').replace(/\r\n/g, '\n')

const NUMBERED: [string, string][] = [
  ['Emberlake: genuine offer', 'legit_emberlake'],
  ['Kothrud: small firm on Gmail', 'demo_kothrud_gmail_small_firm'],
  ['Tarnwick: struck-off company', 'registry_struck_off_tarnwick'],
  ['Halvorn: borrowed CIN', 'registry_cin_mismatch_halvorn'],
  ['Fake IIT placement cell', 'demo_fake_iit_placement'],
  ['Emberlake HR Desk: lookalike', 'demo_emberlake_lookalike_bank'],
  ['Government scheme fee', 'scam_fake_govt_scheme_fee'],
  ['Placement desk on Gmail', 'scam_gmail_placement_desk'],
]
const MORE: [string, string][] = [
  ['Quillmere genuine', 'demo_quillmere_genuine'],
  ['Corvane UPI deposit', 'scam_shared_upi_corvane'],
  ['Telegram task job', 'demo_telegram_task_job'],
  ['BrightPath startup', 'legit_brightpath_young_startup'],
]

function payload(overrides: Partial<AnalyzeResponse> = {}): AnalyzeResponse {
  return {
    overall_risk_score: 0, completeness_percentage: 80, checks: [], summary: 'Analysis completed.',
    risk_band: 'likely legitimate', risk_factors: [], scoring_model: 'rule_based_v2', next_steps: [],
    complaint_summary: '', report_token: null, reportable_indicators: [], ...overrides,
  }
}

async function loadApp(demo: boolean) {
  vi.stubEnv('VITE_DEMO', demo ? '1' : '')
  vi.resetModules()
  const api = await import('./api/client')
  const letters = await import('./demoLetters')
  const { default: App } = await import('./App')
  vi.mocked(api.loadConfig).mockResolvedValue({ link_lookups: false, web_lookup: false, cloud_vision_ocr: false })
  return { App, api, letters }
}

const picker = () => screen.getByRole('region', { name: 'Demo letters (fictional)' })

beforeEach(() => { vi.clearAllMocks(); window.history.replaceState({}, '', '/'); window.scrollTo = vi.fn() as typeof window.scrollTo })
afterEach(() => { cleanup(); vi.unstubAllEnvs() })

describe('demo letters picker', () => {
  it('is not shown without VITE_DEMO, and no letter text is built in', async () => {
    const { App, letters } = await loadApp(false)
    render(<App />)
    expect(await screen.findByLabelText('Paste offer text')).toBeTruthy()
    expect(screen.queryByRole('region', { name: 'Demo letters (fictional)' })).toBeNull()
    expect(screen.queryByText('All companies in these letters are fictional.')).toBeNull()
    expect(letters.DEMO_ENABLED).toBe(false)
    expect(letters.NUMBERED_LETTERS).toEqual([])
    expect(letters.demoLetterText('legit_emberlake')).toBe('')
  })

  it('shows the 8 numbered letters in demo order, then the More group, and the fictional note', async () => {
    const { App } = await loadApp(true)
    render(<App />)
    const buttons = within(picker()).getAllByRole('button')
    expect(buttons.map(b => b.textContent)).toEqual([
      ...NUMBERED.map(([label], i) => `${i + 1}${label}`), ...MORE.map(([label]) => label)])
    NUMBERED.forEach((_, i) => expect(buttons[i].getAttribute('aria-keyshortcuts')).toBe(String(i + 1)))
    MORE.forEach((_, i) => expect(buttons[NUMBERED.length + i].getAttribute('aria-keyshortcuts')).toBeNull())
    expect(within(picker()).getByText('All companies in these letters are fictional.')).toBeTruthy()
  })

  it('bundles every letter exactly as in fixtures/demo', async () => {
    const { letters } = await loadApp(true)
    const stems = readdirSync(FIXTURES).filter(f => f.endsWith('.txt')).map(f => f.replace(/\.txt$/, ''))
    expect(stems.length).toBeGreaterThanOrEqual(12)
    for (const stem of stems) expect(letters.demoLetterText(stem), stem).toBe(fixture(stem))
    for (const [, stem] of [...NUMBERED, ...MORE]) expect(stems).toContain(stem)
  })

  it.each([...NUMBERED, ...MORE])('"%s" fills the text and calls analyze once', async (label, stem) => {
    const { App, api } = await loadApp(true)
    vi.mocked(api.analyze).mockReturnValue(new Promise(() => {}))         // stays loading
    const user = userEvent.setup()
    render(<App />)
    await user.click(within(picker()).getByRole('button', { name: label }))
    await waitFor(() => expect(api.analyze).toHaveBeenCalledTimes(1))
    expect(vi.mocked(api.analyze).mock.calls[0][0]).toBe(fixture(stem))
    expect((screen.getByLabelText('Paste offer text') as HTMLTextAreaElement).value).toBe(fixture(stem))
  })

  it('disables the buttons and shows the loading state while a check runs', async () => {
    const { App, api } = await loadApp(true)
    let finish!: (value: AnalyzeResponse) => void
    vi.mocked(api.analyze).mockReturnValue(new Promise(resolve => { finish = resolve }))
    const user = userEvent.setup()
    render(<App />)
    await user.click(within(picker()).getByRole('button', { name: 'Government scheme fee' }))
    await waitFor(() => expect(api.analyze).toHaveBeenCalledTimes(1))
    for (const button of within(picker()).getAllByRole('button')) expect((button as HTMLButtonElement).disabled).toBe(true)
    expect(screen.getByRole('button', { name: /Checking/ })).toBeTruthy()
    await user.click(within(picker()).getByRole('button', { name: 'Emberlake: genuine offer' }))
    fireEvent.keyDown(document.body, { key: '1' })
    expect(api.analyze).toHaveBeenCalledTimes(1)                             // no second check
    await act(async () => finish(payload({ risk_band: 'high risk', overall_risk_score: 100 })))
    expect(await screen.findByRole('heading', { name: 'High risk', level: 1 })).toBeTruthy()
  })

  it('a click on the result page clears the old verdict before the next letter runs', async () => {
    const { App, api } = await loadApp(true)
    vi.mocked(api.analyze).mockResolvedValueOnce(payload())
    const user = userEvent.setup()
    render(<App />)
    await user.click(within(picker()).getByRole('button', { name: 'Emberlake: genuine offer' }))
    expect(await screen.findByRole('heading', { name: 'No red flags found', level: 1 })).toBeTruthy()
    vi.mocked(api.analyze).mockReturnValueOnce(new Promise(() => {}))
    await user.click(within(picker()).getByRole('button', { name: 'Government scheme fee' }))
    expect(screen.queryByRole('heading', { name: 'No red flags found' })).toBeNull()
    expect((screen.getByLabelText('Paste offer text') as HTMLTextAreaElement).value).toBe(fixture('scam_fake_govt_scheme_fee'))
    await waitFor(() => expect(api.analyze).toHaveBeenCalledTimes(2))
  })

  it.each(NUMBERED.map(([label, stem], i) => [i + 1, label, stem] as const))('key %i runs "%s"', async (n, _label, stem) => {
    const { App, api } = await loadApp(true)
    vi.mocked(api.analyze).mockReturnValue(new Promise(() => {}))
    render(<App />)
    await screen.findByLabelText('Paste offer text')
    fireEvent.keyDown(document.body, { key: String(n) })
    await waitFor(() => expect(api.analyze).toHaveBeenCalledTimes(1))
    expect(vi.mocked(api.analyze).mock.calls[0][0]).toBe(fixture(stem))
  })

  it('ignores number keys while typing in the text box, and 9, 0 and modified keys', async () => {
    const { App, api } = await loadApp(true)
    const user = userEvent.setup()
    render(<App />)
    const box = screen.getByLabelText('Paste offer text') as HTMLTextAreaElement
    await user.type(box, 'Offer 1234567')
    expect(box.value).toBe('Offer 1234567')
    for (const key of ['9', '0']) fireEvent.keyDown(document.body, { key })
    fireEvent.keyDown(document.body, { key: '1', ctrlKey: true })
    fireEvent.keyDown(document.body, { key: '2', altKey: true })
    await new Promise(resolve => setTimeout(resolve, 20))
    expect(api.analyze).not.toHaveBeenCalled()
  })
})
