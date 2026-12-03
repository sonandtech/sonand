import { render, screen } from '@testing-library/react'
import type { TicketDetail } from '../types'
import { Conversation } from './Conversation'

const carla = { id: 2, name: 'Carla TI', email: 'c@x' }
const ana = { id: 1, name: 'Ana Souza', email: 'a@x' }

const ticket: TicketDetail = {
  id: 1, number: 1, code: 'SON-0001', title: 't', description: 'd', category: 'other', priority: 'low',
  status: 'in_progress', requester: ana, assignee: carla,
  created_at: '2026-01-01T10:00:00Z', updated_at: '2026-01-01T10:00:00Z', resolved_at: null, closed_at: null,
  attachments: [], allowed_transitions: [], can_reopen: false, can_manage: false, assignable: [],
  department: { id: 1, name: 'TI' }, source: 'web',
  sla: { state: 'ok', due_at: null, target: null },
  first_response_due_at: null, resolution_due_at: null, first_response_at: null, sla_paused_at: null,
  messages: [
    { id: 1, author: carla, body: 'Pode reiniciar?', internal: false, created_at: '2026-01-01T10:05:00Z', attachments: [] },
    { id: 2, author: carla, body: 'Garantia vencida', internal: true, created_at: '2026-01-01T10:07:00Z', attachments: [] },
  ],
  events: [
    { id: 1, actor: ana, type: 'created', from_value: null, to_value: 'open', created_at: '2026-01-01T10:00:00Z' },
    { id: 2, actor: carla, type: 'status_changed', from_value: 'open', to_value: 'in_progress', created_at: '2026-01-01T10:06:00Z' },
  ],
}

describe('Conversation', () => {
  it('intercala mensagens e eventos em ordem cronológica e marca notas internas', () => {
    render(<Conversation ticket={ticket} currentUserId={1} />)
    const items = screen.getAllByRole('listitem').map((li) => li.textContent)
    expect(items[0]).toContain('Pode reiniciar?')
    expect(items[1]).toContain('alterou o status de Aberto para Em andamento')
    expect(items[2]).toContain('Garantia vencida')
    expect(screen.getByText('Nota interna')).toBeInTheDocument()
    expect(items.join()).not.toContain('abriu o chamado')
  })
})
