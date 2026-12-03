import { CheckCircle2, CircleAlert, CirclePause, Clock } from 'lucide-react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { formatDateTime, formatRelative } from '@/lib/format'
import { cn } from '@/lib/utils'
import { SLA_LABEL, SLA_STYLE } from '../labels'
import type { TicketDetail } from '../types'

type Line = { label: string; tone: 'ok' | 'warn' | 'bad' | 'muted'; text: string; detail?: string }

const TONE = { ok: 'text-emerald-700', warn: 'text-amber-700', bad: 'text-red-700', muted: 'text-muted-foreground' }
const ICON = { ok: CheckCircle2, warn: Clock, bad: CircleAlert, muted: CirclePause }

function firstResponseLine(t: TicketDetail, now: Date): Line {
  const due = t.first_response_due_at!
  if (t.first_response_at) {
    const late = new Date(t.first_response_at) > new Date(due)
    return {
      label: '1ª resposta',
      tone: late ? 'bad' : 'ok',
      text: late ? 'Respondida com atraso' : 'Respondida no prazo',
      detail: formatDateTime(t.first_response_at),
    }
  }
  const past = new Date(due) < now
  return {
    label: '1ª resposta',
    tone: past ? 'bad' : 'warn',
    text: past ? `Estourou ${formatRelative(due, now)}` : `Vence ${formatRelative(due, now)}`,
    detail: `Prazo: ${formatDateTime(due)}`,
  }
}

function resolutionLine(t: TicketDetail, now: Date): Line {
  const due = t.resolution_due_at!
  if (t.status === 'resolved' || t.status === 'closed') {
    const met = t.sla.state === 'met'
    return {
      label: 'Resolução',
      tone: met ? 'ok' : 'bad',
      text: met ? 'Resolvido no prazo' : 'Resolvido com atraso',
      detail: `Prazo era ${formatDateTime(due)}`,
    }
  }
  if (t.sla_paused_at) {
    return {
      label: 'Resolução',
      tone: 'muted',
      text: 'Pausado — aguardando usuário',
      detail: 'O prazo é estendido pelo tempo em pausa',
    }
  }
  const past = new Date(due) < now
  return {
    label: 'Resolução',
    tone: past ? 'bad' : t.sla.state === 'due_soon' && t.sla.target === 'resolution' ? 'warn' : 'ok',
    text: past ? `Estourou ${formatRelative(due, now)}` : `Vence ${formatRelative(due, now)}`,
    detail: `Prazo: ${formatDateTime(due)}`,
  }
}

export function SlaCard({ ticket }: { ticket: TicketDetail }) {
  if (ticket.sla.state === 'none' || !ticket.resolution_due_at) return null
  const now = new Date()
  const lines = [firstResponseLine(ticket, now), resolutionLine(ticket, now)]
  return (
    <Card className="gap-3">
      <CardHeader className="flex-row items-center justify-between">
        <CardTitle className="text-sm">SLA</CardTitle>
        <span className={cn('text-xs font-medium', SLA_STYLE[ticket.sla.state])}>{SLA_LABEL[ticket.sla.state]}</span>
      </CardHeader>
      <CardContent className="space-y-3">
        {lines.map((l) => {
          const Icon = ICON[l.tone]
          return (
            <div key={l.label} className="flex gap-2.5 text-sm">
              <Icon className={cn('mt-0.5 size-4 shrink-0', TONE[l.tone])} aria-hidden />
              <div>
                <div className="text-xs font-medium text-muted-foreground">{l.label}</div>
                <div className={cn('font-medium', TONE[l.tone])}>{l.text}</div>
                {l.detail && <div className="text-xs text-muted-foreground">{l.detail}</div>}
              </div>
            </div>
          )
        })}
        <p className="text-xs text-muted-foreground">Prazos contados em horário útil.</p>
      </CardContent>
    </Card>
  )
}
