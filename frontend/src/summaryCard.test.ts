import { describe, expect, it } from 'vitest'
import type { AnalyzeResponse } from './api/types'
import { buildSummaryCard } from './summaryCard'

describe('visual summary card', () => {
  it('contains the result and completeness but excludes names and offer details', () => {
    const result = {
      risk_band: 'insufficient evidence, verify manually', overall_risk_score: 40, completeness_percentage: 50,
      company_name: 'Private Example Pvt Ltd', summary: 'Candidate secret details',
    } as AnalyzeResponse
    const card = buildSummaryCard(result)
    expect(card).toContain('Verify Manually')
    expect(card).toContain('Insufficient Evidence, Verify Manually')
    expect(card).toContain('40')
    expect(card).toContain('50% information completeness')
    expect(card).not.toContain('Private Example')
    expect(card).not.toContain('Candidate secret')
  })

  it('uses a concise visible title and retains the full verdict for accessibility', () => {
    const result = { risk_band: 'insufficient evidence, verify manually', overall_risk_score: 50, completeness_percentage: 40 } as AnalyzeResponse
    const card = buildSummaryCard(result)
    expect(card).toContain('>Verify Manually</text>')
    expect(card).toContain('Insufficient Evidence, Verify Manually')
  })

  it('escapes untrusted result labels before placing them in SVG', () => {
    const result = { risk_band: '<script>', overall_risk_score: 2, completeness_percentage: 0 } as AnalyzeResponse
    expect(buildSummaryCard(result)).toContain('&lt;Script&gt;')
    expect(buildSummaryCard(result)).not.toContain('<script>')
  })
})
