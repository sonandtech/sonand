import { Link } from 'react-router-dom'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { formatDateTime } from '@/lib/format'
import { cn } from '@/lib/utils'
import { formatDelta, KIND_LABEL } from './labels'
import type { Movement } from './types'

export function MovementsTable({ movements, showItem }: { movements: Movement[]; showItem?: boolean }) {
  if (!movements.length) return <p className="py-6 text-center text-sm text-muted-foreground">Nenhuma movimentação.</p>
  return (
    <Table>
      <TableHeader>
        <TableRow>
          <TableHead>Data</TableHead>
          {showItem && <TableHead>Item</TableHead>}
          <TableHead>Tipo</TableHead>
          <TableHead className="text-right">Qtd.</TableHead>
          <TableHead className="text-right">Saldo</TableHead>
          <TableHead>Detalhes</TableHead>
          <TableHead>Por</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {movements.map((m) => (
          <TableRow key={m.id}>
            <TableCell className="whitespace-nowrap text-muted-foreground">{formatDateTime(m.created_at)}</TableCell>
            {showItem && (
              <TableCell>
                <Link to={`/estoque/${m.item.id}`} className="font-medium hover:underline">
                  {m.item.name}
                </Link>
              </TableCell>
            )}
            <TableCell>{KIND_LABEL[m.kind]}</TableCell>
            <TableCell
              className={cn(
                'text-right font-medium tabular-nums',
                m.delta > 0 ? 'text-emerald-700' : m.delta < 0 ? 'text-red-700' : 'text-muted-foreground',
              )}
            >
              {formatDelta(m.delta)}
            </TableCell>
            <TableCell className="text-right tabular-nums">{m.balance_after}</TableCell>
            <TableCell className="max-w-72 text-sm">
              {m.ticket && (
                <Link to={`/tickets/${m.ticket.id}`} className="mr-2 font-medium text-primary hover:underline">
                  {m.ticket.code}
                </Link>
              )}
              {m.recipient && <span className="mr-2">→ {m.recipient.name}</span>}
              {m.notes && <span className="text-muted-foreground">{m.notes}</span>}
            </TableCell>
            <TableCell className="whitespace-nowrap text-muted-foreground">{m.created_by.name}</TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  )
}
