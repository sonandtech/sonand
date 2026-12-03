import type { ReactNode } from 'react'
import { useNavigate } from 'react-router-dom'
import { Loader2, RotateCcw } from 'lucide-react'
import { toast } from 'sonner'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Select, SelectContent, SelectItem, SelectSeparator, SelectTrigger, SelectValue } from '@/components/ui/select'
import { formatDateTime } from '@/lib/format'
import type { User } from '@/lib/types'
import { useDepartments } from '@/modules/setores/api'
import { useReopenTicket, useUpdateTicket } from '../api'
import { CATEGORIES, CATEGORY_LABEL, PRIORITIES, PRIORITY_LABEL, STATUS_ACTION } from '../labels'
import type { Category, Priority, TicketDetail, TicketUpdate } from '../types'
import { PriorityLabel } from './badges'
import { SlaCard } from './SlaCard'
import { TicketAccessCard } from '@/modules/acessos/TicketAccessCard'
import { TicketInventoryCard } from '@/modules/estoque/TicketInventoryCard'

const NONE = '__none__'

export function TicketSidebar({ ticket, user }: { ticket: TicketDetail; user: User }) {
  const navigate = useNavigate()
  const update = useUpdateTicket(ticket.id)
  const reopen = useReopenTicket(ticket.id)
  // quem atende o setor do chamado gerencia; fora dele, a pessoa é só solicitante
  const staff = ticket.can_manage
  const { data: departments } = useDepartments()

  const change = (data: TicketUpdate, msg: string) =>
    update.mutate(data, { onSuccess: () => toast.success(msg), onError: (e) => toast.error(e.message) })

  const transfer = (departmentId: number) => {
    const name = departments?.find((d) => d.id === departmentId)?.name
    update.mutate(
      { department_id: departmentId },
      {
        onSuccess: (t) => {
          toast.success(`Chamado transferido para ${name ?? 'outro setor'}`)
          // sem acesso ao setor novo: o chamado sai da sua visão
          if (!t.can_manage && t.requester.id !== user.id) navigate('/tickets')
        },
        onError: (e) => toast.error(e.message),
      },
    )
  }

  const assignees = ticket.assignable
  const canTransfer = staff && ticket.status !== 'closed' && (departments?.length ?? 0) > 1
  const departmentMissing = !departments?.some((d) => d.id === ticket.department.id)
  const assigneeMissing = ticket.assignee && !assignees.some((u) => u.id === ticket.assignee!.id)

  return (
    <div className="space-y-4">
      {staff && ticket.allowed_transitions.length > 0 && (
        <Card className="gap-3">
          <CardHeader>
            <CardTitle className="text-sm">Ações</CardTitle>
          </CardHeader>
          <CardContent className="flex flex-col gap-2">
            {ticket.status === 'open' && !ticket.assignee && (
              <Button
                disabled={update.isPending}
                onClick={() => change({ assignee_id: user.id, status: 'in_progress' }, 'Chamado assumido')}
              >
                Assumir chamado
              </Button>
            )}
            {ticket.allowed_transitions.map((s) => (
              <Button
                key={s}
                variant={s === 'resolved' ? 'default' : 'outline'}
                disabled={update.isPending}
                onClick={() => change({ status: s }, 'Status atualizado')}
              >
                {update.isPending && update.variables?.status === s && <Loader2 className="animate-spin" />}
                {STATUS_ACTION[s]}
              </Button>
            ))}
          </CardContent>
        </Card>
      )}

      {!staff && ticket.can_reopen && (
        <Card className="gap-3">
          <CardContent className="space-y-2">
            <p className="text-sm text-muted-foreground">O problema voltou ou não foi resolvido?</p>
            <Button
              variant="outline"
              className="w-full"
              disabled={reopen.isPending}
              onClick={() =>
                reopen.mutate(undefined, {
                  onSuccess: () => toast.success('Chamado reaberto'),
                  onError: (e) => toast.error(e.message),
                })
              }
            >
              <RotateCcw /> Reabrir chamado
            </Button>
          </CardContent>
        </Card>
      )}

      {staff && <SlaCard ticket={ticket} />}

      {staff && ticket.category === 'equipment_request' && <TicketInventoryCard ticket={ticket} />}
      {staff && (ticket.category === 'system_access' || ticket.category === 'physical_access') && (
        <TicketAccessCard ticket={ticket} />
      )}

      <Card className="gap-3">
        <CardHeader>
          <CardTitle className="text-sm">Detalhes</CardTitle>
        </CardHeader>
        <CardContent>
          <dl className="space-y-3 text-sm">
            <Field label="Setor">
              {canTransfer ? (
                <Select value={String(ticket.department.id)} onValueChange={(v) => transfer(Number(v))} disabled={update.isPending}>
                  <SelectTrigger aria-label="Setor">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    {departmentMissing && <SelectItem value={String(ticket.department.id)}>{ticket.department.name}</SelectItem>}
                    {departments!.map((d) => (
                      <SelectItem key={d.id} value={String(d.id)}>
                        {d.name}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              ) : (
                ticket.department.name
              )}
            </Field>
            <Field label="Responsável">
              {staff && ticket.status !== 'closed' ? (
                <Select
                  value={ticket.assignee ? String(ticket.assignee.id) : NONE}
                  onValueChange={(v) =>
                    change({ assignee_id: v === NONE ? null : Number(v) }, 'Responsável atualizado')
                  }
                  disabled={update.isPending}
                >
                  <SelectTrigger aria-label="Responsável">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value={NONE}>Sem responsável</SelectItem>
                    <SelectSeparator />
                    {assigneeMissing && <SelectItem value={String(ticket.assignee!.id)}>{ticket.assignee!.name}</SelectItem>}
                    {assignees.map((u) => (
                      <SelectItem key={u.id} value={String(u.id)}>
                        {u.name}
                        {u.id === user.id ? ' (você)' : ''}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              ) : (
                <span className={ticket.assignee ? '' : 'text-muted-foreground'}>{ticket.assignee?.name ?? 'Aguardando triagem'}</span>
              )}
            </Field>
            <Field label="Prioridade">
              {staff && ticket.status !== 'closed' ? (
                <Select
                  value={ticket.priority}
                  onValueChange={(v) => change({ priority: v as Priority }, 'Prioridade atualizada')}
                  disabled={update.isPending}
                >
                  <SelectTrigger aria-label="Prioridade">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    {PRIORITIES.map((p) => (
                      <SelectItem key={p} value={p}>
                        {PRIORITY_LABEL[p]}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              ) : (
                <PriorityLabel priority={ticket.priority} />
              )}
            </Field>
            <Field label="Categoria">
              {staff && ticket.status !== 'closed' ? (
                <Select
                  value={ticket.category}
                  onValueChange={(v) => change({ category: v as Category }, 'Categoria atualizada')}
                  disabled={update.isPending}
                >
                  <SelectTrigger aria-label="Categoria">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    {CATEGORIES.map((c) => (
                      <SelectItem key={c} value={c}>
                        {CATEGORY_LABEL[c]}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              ) : (
                CATEGORY_LABEL[ticket.category]
              )}
            </Field>
            <Field label="Solicitante">
              {ticket.requester.name}
              <div className="text-xs text-muted-foreground">{ticket.requester.email}</div>
            </Field>
            <Field label="Aberto em">{formatDateTime(ticket.created_at)}</Field>
            <Field label="Atualizado em">{formatDateTime(ticket.updated_at)}</Field>
            {ticket.resolved_at && <Field label="Resolvido em">{formatDateTime(ticket.resolved_at)}</Field>}
            {ticket.closed_at && <Field label="Fechado em">{formatDateTime(ticket.closed_at)}</Field>}
          </dl>
        </CardContent>
      </Card>
    </div>
  )
}

function Field({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="space-y-1">
      <dt className="text-xs font-medium text-muted-foreground">{label}</dt>
      <dd>{children}</dd>
    </div>
  )
}
