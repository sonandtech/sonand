import { render, screen } from '@testing-library/react'
import { SlaIndicator } from './SlaIndicator'

describe('SlaIndicator', () => {
  it('mostra prazo relativo quando o SLA está correndo', () => {
    const due = new Date(Date.now() + 3 * 3600_000).toISOString()
    render(<SlaIndicator sla={{ state: 'ok', due_at: due, target: 'resolution' }} />)
    expect(screen.getByText(/Vence em 3 horas/)).toBeInTheDocument()
  })

  it('mostra estouro e estados finais', () => {
    const due = new Date(Date.now() - 2 * 3600_000).toISOString()
    const { rerender } = render(<SlaIndicator sla={{ state: 'breached', due_at: due, target: 'first_response' }} />)
    expect(screen.getByText(/Estourou há 2 horas/)).toBeInTheDocument()
    rerender(<SlaIndicator sla={{ state: 'breached', due_at: due, target: 'resolution' }} status="closed" />)
    expect(screen.getByText('Fora do prazo')).toBeInTheDocument()
    rerender(<SlaIndicator sla={{ state: 'paused', due_at: due, target: 'resolution' }} />)
    expect(screen.getByText('Pausado')).toBeInTheDocument()
    rerender(<SlaIndicator sla={{ state: 'met', due_at: due, target: 'resolution' }} />)
    expect(screen.getByText('Cumprido')).toBeInTheDocument()
    rerender(<SlaIndicator sla={{ state: 'none', due_at: null, target: null }} />)
    expect(screen.getByText('—')).toBeInTheDocument()
  })
})
