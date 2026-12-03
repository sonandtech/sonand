import { useState, type FormEvent } from 'react'
import { Loader2 } from 'lucide-react'
import { toast } from 'sonner'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Select, SelectContent, SelectItem, SelectSeparator, SelectTrigger, SelectValue } from '@/components/ui/select'
import { useActiveUsers } from '@/modules/estoque/api'
import { useCreateGrant, useResources } from './api'
import { endOfDaySP, KIND_LABEL } from './labels'
import type { ResourceKind } from './types'

const REQUESTER = '__requester__'

export function GrantForm({
  ticketId,
  kinds,
  onDone,
}: {
  ticketId?: number
  kinds?: ResourceKind[]
  onDone?: () => void
}) {
  const fromTicket = ticketId !== undefined
  const { data: resources } = useResources()
  const { data: users } = useActiveUsers()
  const create = useCreateGrant()
  const [resource, setResource] = useState('')
  const [user, setUser] = useState(fromTicket ? REQUESTER : '')
  const [until, setUntil] = useState('')
  const [notes, setNotes] = useState('')

  const options = (resources ?? []).filter((r) => !kinds || kinds.includes(r.kind))
  const groups = (['door', 'm365_group', 'm365_license'] as ResourceKind[])
    .map((k) => ({ kind: k, items: options.filter((r) => r.kind === k) }))
    .filter((g) => g.items.length)

  const submit = (e: FormEvent) => {
    e.preventDefault()
    if (!resource) return toast.error('Escolha o recurso.')
    if (!user) return toast.error('Escolha a pessoa.')
    create.mutate(
      {
        resource_id: Number(resource),
        user_id: user === REQUESTER ? null : Number(user),
        ticket_id: ticketId ?? null,
        expires_at: until ? endOfDaySP(until) : null,
        notes: notes.trim() || undefined,
      },
      {
        onSuccess: (g) => {
          if (g.status === 'failed') toast.error(`Não foi possível conceder: ${g.last_error}`)
          else toast.success(`Acesso concedido a ${g.user.name}`)
          setResource('')
          setUntil('')
          setNotes('')
          onDone?.()
        },
        onError: (err) => toast.error(err.message),
      },
    )
  }

  if (resources && !options.length)
    return <p className="text-sm text-muted-foreground">Nenhum recurso cadastrado. Um admin cadastra em “Recursos”.</p>

  return (
    <form onSubmit={submit} className="grid gap-3">
      <div className="space-y-1.5">
        <Label>Recurso</Label>
        <Select value={resource} onValueChange={setResource}>
          <SelectTrigger aria-label="Recurso" className="w-full">
            <SelectValue placeholder="Porta, grupo ou licença" />
          </SelectTrigger>
          <SelectContent>
            {groups.map((g, i) => (
              <div key={g.kind}>
                {i > 0 && <SelectSeparator />}
                <div className="px-2 py-1 text-xs font-medium text-muted-foreground">{KIND_LABEL[g.kind]}</div>
                {g.items.map((r) => (
                  <SelectItem key={r.id} value={String(r.id)}>
                    {r.name}
                  </SelectItem>
                ))}
              </div>
            ))}
          </SelectContent>
        </Select>
      </div>
      <div className="space-y-1.5">
        <Label>Pessoa</Label>
        <Select value={user} onValueChange={setUser}>
          <SelectTrigger aria-label="Pessoa" className="w-full">
            <SelectValue placeholder="Escolha a pessoa" />
          </SelectTrigger>
          <SelectContent>
            {fromTicket && (
              <>
                <SelectItem value={REQUESTER}>Solicitante do chamado</SelectItem>
                <SelectSeparator />
              </>
            )}
            {(users ?? []).map((u) => (
              <SelectItem key={u.id} value={String(u.id)}>
                {u.name}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>
      <div className="space-y-1.5">
        <Label htmlFor="grant-until">Válido até (opcional)</Label>
        <Input id="grant-until" type="date" value={until} onChange={(e) => setUntil(e.target.value)} />
        <p className="text-xs text-muted-foreground">Para visitantes e prestadores: o acesso cai sozinho no fim do dia.</p>
      </div>
      <div className="space-y-1.5">
        <Label htmlFor="grant-notes">Observação</Label>
        <Input id="grant-notes" value={notes} onChange={(e) => setNotes(e.target.value)} maxLength={500} />
      </div>
      <Button type="submit" disabled={create.isPending}>
        {create.isPending && <Loader2 className="animate-spin" />}
        Conceder acesso
      </Button>
    </form>
  )
}
