import type { AnalyzeResponse } from './api/types'

const colors: Record<string, string> = {
  'high risk': '#f87171',
  'verify manually': '#fbbf24',
  'insufficient evidence': '#fbbf24',
  'likely legitimate': '#34d399',
}

function escapeXml(value: string): string {
  return value.replace(/[&<>"']/g, char => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&apos;' })[char]!)
}

export function buildSummaryCard(result: AnalyzeResponse): string {
  const band = result.risk_band ?? 'insufficient evidence'
  const colorKey = band === 'insufficient evidence, verify manually' ? 'insufficient evidence' : band
  const accent = colors[colorKey.toLowerCase()] ?? '#93c5fd'
  const score = Number.isInteger(result.overall_risk_score) ? result.overall_risk_score : result.overall_risk_score.toFixed(1)
  const title = band === 'insufficient evidence, verify manually'
    ? 'Verify Manually'
    : band === 'likely legitimate'
      ? 'No Red Flags Found'
      : band === 'high risk'
        ? 'High Risk'
        : 'Review Required'
  const caveat = 'Automated triage, not proof that an offer is genuine or fake.'
  const accessibleTitle = escapeXml(title)
  return `<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="675" viewBox="0 0 1200 675" role="img" aria-labelledby="title desc"><title id="title">Offer check summary</title><desc id="desc">${accessibleTitle}. Risk score ${score} out of 100, ${result.completeness_percentage}% information completeness. ${caveat}</desc><rect width="1200" height="675" rx="36" fill="#090b10"/><rect x="44" y="44" width="1112" height="587" rx="28" fill="#11151d" stroke="#323a47" stroke-width="2"/><rect x="44" y="44" width="12" height="587" rx="6" fill="${accent}"/><text x="92" y="125" fill="#aab5c5" font-family="Arial,sans-serif" font-size="25" letter-spacing="4">OFFER SHIELD · CHECK SUMMARY</text><text x="92" y="250" fill="#f4f6fb" font-family="Georgia,serif" font-size="68">${title}</text><text x="96" y="330" fill="#aab5c5" font-family="Arial,sans-serif" font-size="22" letter-spacing="2">RISK SCORE</text><text x="96" y="420" fill="${accent}" font-family="Arial,sans-serif" font-size="86" font-weight="700">${escapeXml(String(score))}<tspan fill="#aab5c5" font-size="34"> / 100</tspan></text><text x="96" y="470" fill="#d9dfeb" font-family="Arial,sans-serif" font-size="30">${escapeXml(String(result.completeness_percentage))}% information completeness</text><line x1="96" y1="500" x2="1104" y2="500" stroke="#323a47"/><text x="96" y="548" fill="#aab5c5" font-family="Arial,sans-serif" font-size="24">${caveat}</text><text x="96" y="590" fill="#718096" font-family="Arial,sans-serif" font-size="18">No offer text, file contents, company name, or candidate details are included.</text></svg>`
}

export async function downloadSummaryCard(result: AnalyzeResponse): Promise<void> {
  const blob = new Blob([buildSummaryCard(result)], { type: 'image/svg+xml;charset=utf-8' })
  const sourceUrl = URL.createObjectURL(blob)
  const image = new Image()
  try {
    const rendered = new Promise<void>((resolve, reject) => {
      image.onload = () => resolve()
      image.onerror = () => reject(new Error('Could not render summary card'))
    })
    image.src = sourceUrl
    await rendered
    const canvas = document.createElement('canvas')
    canvas.width = 1200
    canvas.height = 675
    const context = canvas.getContext('2d')
    if (!context) throw new Error('Canvas is unavailable')
    context.fillStyle = '#090b10'
    context.fillRect(0, 0, canvas.width, canvas.height)
    context.drawImage(image, 0, 0, canvas.width, canvas.height)
    const png = await new Promise<Blob>((resolve, reject) =>
      canvas.toBlob(value => value ? resolve(value) : reject(new Error('Could not create PNG')), 'image/png'))
    const url = URL.createObjectURL(png)
    const link = document.createElement('a')
    link.href = url
    link.download = 'offer-check-summary.png'
    link.click()
    setTimeout(() => URL.revokeObjectURL(url), 10_000)
  } finally {
    URL.revokeObjectURL(sourceUrl)
  }
}
