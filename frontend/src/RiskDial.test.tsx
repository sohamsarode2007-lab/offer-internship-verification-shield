import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { RiskDial } from './RiskDial'

describe('RiskDial', () => {
  it('describes the score and band for assistive technology', () => {
    render(<RiskDial score={75} band="high risk" />)
    expect(screen.getByRole('img').getAttribute('aria-label')).toContain('75 out of 100, high risk')
    expect(screen.getByText(/not a probability/)).toBeTruthy()
  })

  it('keeps out-of-range scores on the dial', () => {
    const { container } = render(<RiskDial score={140} band="high risk" />)
    expect(container.innerHTML).not.toContain('NaN')
  })
})
