import { useState } from 'react'
import { Link } from 'react-router-dom'
import { PackageMinus } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import type { TicketDetail } from '@/modules/tickets/types'
import { useTicketMovements } from './api'
import { MovementForm } from './MovementForm'

/** No chamado de "Pedido de equipamento": o que já saiu do estoque e atalho para dar saída. */
export function TicketInventoryCard({ ticket }: { ticket: TicketDetail }) {
  const { data: movements } = useTicketMovements(ticket.id, true)
  const [open, setOpen] = useState(false)
  const closed = ticket.status === 'closed'

  return (
    <Card className="gap-3">
      <CardHeader>
        <CardTitle className="text-sm">Estoque</CardTitle>
      </CardHeader>
      <CardContent className="space-y-3">
        {movements?.length ? (
          <ul className="space-y-1.5 text-sm">
            {movements.map((m) => (
              <li key={m.id} className="flex justify-between gap-2">
                <Link to={`/estoque/${m.item.id}`} className="truncate hover:underline">
                  {m.item.name}
                </Link>
                <span className="shrink-0 tabular-nums text-muted-foreground">
                  {-m.delta} {m.item.unit}
                </span>
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-sm text-muted-foreground">Nenhum item entregue por este chamado.</p>
        )}
        {!closed &&
          (open ? (
            <MovementForm ticketId={ticket.id} defaultRecipientId={ticket.requester.id} onDone={() => setOpen(false)} />
          ) : (
            <Button variant="outline" className="w-full" onClick={() => setOpen(true)}>
              <PackageMinus /> Dar saída de item
            </Button>
          ))}
      </CardContent>
    </Card>
  )
}
