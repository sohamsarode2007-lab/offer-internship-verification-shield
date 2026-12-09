const CX = 100
const CY = 100
const R = 80

function point(score: number, radius = R): [number, number] {
  const angle = (Math.min(100, Math.max(0, score)) / 100) * Math.PI
  return [CX - radius * Math.cos(angle), CY - radius * Math.sin(angle)]
}

function arc(from: number, to: number): string {
  const [x1, y1] = point(from)
  const [x2, y2] = point(to)
  return `M ${x1.toFixed(2)} ${y1.toFixed(2)} A ${R} ${R} 0 0 1 ${x2.toFixed(2)} ${y2.toFixed(2)}`
}

export function RiskDial({ score, band }: { score: number; band: string }) {
  const [nx, ny] = point(score, 58)
  const [tx, ty] = point(score)
  return <figure style={{ margin: '14px 0 0' }}>
    <svg viewBox="0 0 200 118" width="100%" style={{ maxWidth: 260 }} role="img"
      aria-label={`Rule-based risk indicator: ${Math.round(score)} out of 100, ${band}. Bands: 0 to 30, 31 to 60, 61 and above.`}>
      <path d={arc(0, 29.5)} fill="none" stroke="currentColor" strokeWidth="5" opacity="0.5" />
      <path d={arc(30.5, 59.5)} fill="none" stroke="currentColor" strokeWidth="9" strokeDasharray="5 3" opacity="0.8" />
      <path d={arc(60.5, 100)} fill="none" stroke="currentColor" strokeWidth="14" />
      <line x1={CX} y1={CY} x2={nx} y2={ny} stroke="currentColor" strokeWidth="3" strokeLinecap="round" />
      <circle cx={CX} cy={CY} r="6" fill="currentColor" />
      <circle cx={tx} cy={ty} r="5" fill="none" stroke="currentColor" strokeWidth="2.5" />
      <text x="14" y="114" fontSize="10" fill="currentColor">0 · lower risk</text>
      <text x="176" y="114" textAnchor="end" fontSize="10" fill="currentColor">higher risk · 100</text>
    </svg>
    <figcaption style={{ fontSize: 12, opacity: 0.8, whiteSpace: 'nowrap' }}>Rule-based score, not a probability.</figcaption>
  </figure>
}
