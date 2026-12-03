import { useState, type FormEvent } from 'react'
import { Loader2 } from 'lucide-react'
import { toast } from 'sonner'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Select, SelectContent, SelectItem, SelectSeparator, SelectTrigger, SelectValue } from '@/components/ui/select'
import { useTickets } from '@/modules/tickets/api'
import { useActiveUsers, useAddMovement, useItems } from './api'
import { KIND_LABEL } from './labels'
import type { Item, MovementKind } from './types'

const NONE = '__none__'

/**
 * Registra entrada, saída ou ajuste.
 * - Na página do item: `item` fixo, escolhe o tipo e (na saída) o chamado.
 * - No chamado: `ticketId` fixo, só saída, escolhe o item.
 */
export function MovementForm({
  item,
  ticketId,
  defaultRecipientId,
  onDone,
}: {
  item?: Item
  ticketId?: number
  defaultRecipientId?: number
  onDone?: () => void
}) {
  const fromTicket = ticketId !== undefined
  const [kind, setKind] = useState<MovementKind>(fromTicket ? 'exit' : 'entry')
  const [itemId, setItemId] = useState<string>(item ? String(item.id) : '')
  const [quantity, setQuantity] = useState('1')
  const [ticket, setTicket] = useState<string>(fromTicket ? String(ticketId) : NONE)
  const [recipient, setRecipient] = useState<string>(defaultRecipientId ? String(defaultRecipientId) : NONE)
  const [notes, setNotes] = useState('')
  const add = useAddMovement()

  const isExit = kind === 'exit'
  const { data: items } = useItems({})
  const { data: users } = useActiveUsers(isExit)
  const { data: tickets } = useTickets({
    category: ['equipment_request'],
    status: ['open', 'in_progress', 'waiting_user'],
    page_size: 100,
  })
  const selected = item ?? items?.find((i) => String(i.id) === itemId)

  const submit = (e: FormEvent) => {
    e.preventDefault()
    if (!selected) return toast.error('Escolha o item.')
    add.mutate(
      {
        item: selected.id,
        kind,
        quantity: Number(quantity),
        notes: notes.trim() || undefined,
        ticket_id: isExit && ticket !== NONE ? Number(ticket) : null,
        recipient_id: isExit && recipient !== NONE ? Number(recipient) : null,
      },
      {
        onSuccess: () => {
          toast.success(`${KIND_LABEL[kind]} registrada`)
          setQuantity('1')
          setNotes('')
          onDone?.()
        },
        onError: (err) => toast.error(err.message),
      },
    )
  }

  return (
    <form onSubmit={submit} className="space-y-3">
      {!fromTicket && (
        <div className="flex flex-wrap gap-1 rounded-lg bg-muted p-1" role="radiogroup" aria-label="Tipo de movimentação">
          {(['entry', 'exit', 'adjustment'] as MovementKind[]).map((k) => (
            <button
              key={k}
              type="button"
              role="radio"
              aria-checked={kind === k}
              onClick={() => setKind(k)}
              className={`flex-1 rounded-md px-3 py-1.5 text-sm font-medium ${kind === k ? 'bg-card shadow-xs' : 'text-muted-foreground'}`}
            >
              {k === 'adjustment' ? 'Ajuste' : KIND_LABEL[k]}
            </button>
          ))}
        </div>
      )}
      {!item && (
        <div className="space-y-1.5">
          <Label>Item</Label>
          <Select value={itemId} onValueChange={setItemId}>
            <SelectTrigger aria-label="Item" className="w-full">
              <SelectValue placeholder="Escolha o item" />
            </SelectTrigger>
            <SelectContent>
              {(items ?? []).map((i) => (
                <SelectItem key={i.id} value={String(i.id)} disabled={i.quantity === 0}>
                  {i.name} · {i.quantity} {i.unit}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
      )}
      <div className="space-y-1.5">
        <Label htmlFor="mv-qty">{kind === 'adjustment' ? 'Quantidade contada' : 'Quantidade'}</Label>
        <Input
          id="mv-qty"
          type="number"
          min={kind === 'adjustment' ? 0 : 1}
          max={isExit && selected ? selected.quantity : undefined}
          value={quantity}
          onChange={(e) => setQuantity(e.target.value)}
          required
        />
        {selected && (
          <p className="text-xs text-muted-foreground">
            Saldo atual: {selected.quantity} {selected.unit}
          </p>
        )}
      </div>
      {isExit && !fromTicket && (
        <div className="space-y-1.5">
          <Label>Chamado (pedido de equipamento)</Label>
          <Select
            value={ticket}
            onValueChange={(v) => {
              setTicket(v)
              const t = tickets?.items.find((x) => String(x.id) === v)
              if (t) setRecipient(String(t.requester.id))
            }}
          >
            <SelectTrigger aria-label="Chamado" className="w-full">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value={NONE}>Sem chamado</SelectItem>
              <SelectSeparator />
              {(tickets?.items ?? []).map((t) => (
                <SelectItem key={t.id} value={String(t.id)}>
                  {t.code} · {t.title}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
      )}
      {isExit && (
        <div className="space-y-1.5">
          <Label>Entregue para</Label>
          <Select value={recipient} onValueChange={setRecipient}>
            <SelectTrigger aria-label="Entregue para" className="w-full">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value={NONE}>{fromTicket || ticket !== NONE ? 'Solicitante do chamado' : 'Não informado'}</SelectItem>
              <SelectSeparator />
              {(users ?? []).map((u) => (
                <SelectItem key={u.id} value={String(u.id)}>
                  {u.name}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
      )}
      <div className="space-y-1.5">
        <Label htmlFor="mv-notes">Observação</Label>
        <Input
          id="mv-notes"
          value={notes}
          onChange={(e) => setNotes(e.target.value)}
          maxLength={500}
          placeholder={kind === 'entry' ? 'NF 1234, fornecedor…' : kind === 'adjustment' ? 'Motivo do ajuste' : 'Patrimônio, nº de série…'}
        />
      </div>
      <Button type="submit" disabled={add.isPending} className="w-full">
        {add.isPending && <Loader2 className="animate-spin" />}
        Registrar {KIND_LABEL[kind].toLowerCase()}
      </Button>
    </form>
  )
}
