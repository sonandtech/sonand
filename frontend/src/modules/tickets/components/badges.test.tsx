import { render, screen } from '@testing-library/react'
import { PriorityLabel, StatusBadge } from './badges'

describe('badges', () => {
  it('mostra rótulos em português', () => {
    render(
      <>
        <StatusBadge status="waiting_user" />
        <PriorityLabel priority="high" />
      </>,
    )
    expect(screen.getByText('Aguardando usuário')).toBeInTheDocument()
    expect(screen.getByText('Alta')).toBeInTheDocument()
  })
})
