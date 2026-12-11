// Demo letters for the "Demo letters (fictional)" picker. Built in only when VITE_DEMO=1; a normal
// build contains neither the picker nor any letter text (checked by build.test.ts).
// The texts come straight from fixtures/demo, the same files the backend tests score.

export const DEMO_ENABLED = import.meta.env.VITE_DEMO === '1'

export type DemoLetter = { stem: string; label: string }

/** Demo order; keys 1-8 run these. */
export const NUMBERED_LETTERS: DemoLetter[] = !DEMO_ENABLED ? [] : [
  { stem: 'legit_emberlake', label: 'Emberlake: genuine offer' },
  { stem: 'demo_kothrud_gmail_small_firm', label: 'Kothrud: small firm on Gmail' },
  { stem: 'registry_struck_off_tarnwick', label: 'Tarnwick: struck-off company' },
  { stem: 'registry_cin_mismatch_halvorn', label: 'Halvorn: borrowed CIN' },
  { stem: 'demo_fake_iit_placement', label: 'Fake IIT placement cell' },
  { stem: 'demo_emberlake_lookalike_bank', label: 'Emberlake HR Desk: lookalike' },
  { stem: 'scam_fake_govt_scheme_fee', label: 'Government scheme fee' },
  { stem: 'scam_gmail_placement_desk', label: 'Placement desk on Gmail' },
]

/** The smaller "More" group; no number keys. */
export const MORE_LETTERS: DemoLetter[] = !DEMO_ENABLED ? [] : [
  { stem: 'demo_quillmere_genuine', label: 'Quillmere genuine' },
  { stem: 'scam_shared_upi_corvane', label: 'Corvane UPI deposit' },
  { stem: 'demo_telegram_task_job', label: 'Telegram task job' },
  { stem: 'legit_brightpath_young_startup', label: 'BrightPath startup' },
]

const RAW: Record<string, string> = DEMO_ENABLED
  ? import.meta.glob<string>('../../fixtures/demo/*.txt', { query: '?raw', import: 'default', eager: true })
  : {}

/** The letter's text with LF line endings, or '' when the demo letters are not built in. */
export function demoLetterText(stem: string): string {
  if (!DEMO_ENABLED) return ''
  return (RAW[`../../fixtures/demo/${stem}.txt`] ?? '').replace(/\r\n/g, '\n')
}
