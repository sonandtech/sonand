import { useState } from 'react'
import { KeyRound } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import type { TicketDetail } from '@/modules/tickets/types'
import { useGrants } from './api'
import { GrantActions } from './GrantActions'
import { GrantForm } from './GrantForm'
import { STATUS_LABEL } from './labels'

/** Em chamados de "Acesso a sistema" / "Acesso físico": acessos já concedidos e atalho para conceder. */
export function TicketAccessCard({ ticket }: { ticket: TicketDetail }) {
  const { data: grants } = useGrants({ ticket_id: ticket.id })
  const [open, setOpen] = useState(false)
  const physical = ticket.category === 'physical_access'

  return (
    <Card className="gap-3">
      <CardHeader>
        <CardTitle className="text-sm">Acessos</CardTitle>
      </CardHeader>
      <CardContent className="space-y-3">
        {grants?.length ? (
          <ul className="space-y-3 text-sm">
            {grants.map((g) => (
              <li key={g.id} className="space-y-1">
                <div className="flex justify-between gap-2">
                  <span className="truncate font-medium">{g.resource.name}</span>
                  <span className={`shrink-0 text-xs ${g.status === 'active' ? 'text-emerald-700' : 'text-muted-foreground'}`}>
                    {STATUS_LABEL[g.status].label}
                  </span>
                </div>
                <div className="text-xs text-muted-foreground">{g.user.name}</div>
                {g.last_error && <div className="text-xs text-red-700">{g.last_error}</div>}
                <GrantActions grant={g} compact />
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-sm text-muted-foreground">Nenhum acesso concedido por este chamado.</p>
        )}
        {ticket.status !== 'closed' &&
          (open ? (
            <GrantForm ticketId={ticket.id} kinds={physical ? ['door'] : ['m365_group', 'm365_license']} onDone={() => setOpen(false)} />
          ) : (
            <Button variant="outline" className="w-full" onClick={() => setOpen(true)}>
              <KeyRound /> Conceder acesso
            </Button>
          ))}
      </CardContent>
    </Card>
  )
}
