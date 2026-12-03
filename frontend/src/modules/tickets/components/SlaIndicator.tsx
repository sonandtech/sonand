import { AlarmClock, CheckCircle2, CircleAlert, CirclePause, Clock } from 'lucide-react'
import { formatDateTime, formatRelative } from '@/lib/format'
import { cn } from '@/lib/utils'
import { SLA_LABEL, SLA_STYLE } from '../labels'
import type { SlaInfo, Status } from '../types'

const ICON = { none: Clock, ok: Clock, due_soon: AlarmClock, breached: CircleAlert, paused: CirclePause, met: CheckCircle2 }
const TARGET = { first_response: '1ª resposta', resolution: 'Resolução' }

/** Indicador compacto para a tabela: estado + prazo relativo. */
export function SlaIndicator({ sla, status }: { sla: SlaInfo; status?: Status }) {
  if (sla.state === 'none') return <span className="text-muted-foreground">—</span>
  const Icon = ICON[sla.state]
  const done = status === 'resolved' || status === 'closed'
  if (done && sla.state === 'breached') {
    return (
      <span className={cn('inline-flex items-center gap-1.5 text-sm font-medium', SLA_STYLE.breached)}>
        <Icon className="size-3.5 shrink-0" aria-hidden />
        Fora do prazo
      </span>
    )
  }
  const running = sla.state === 'ok' || sla.state === 'due_soon' || sla.state === 'breached'
  return (
    <span
      className={cn('inline-flex items-center gap-1.5 text-sm font-medium', SLA_STYLE[sla.state])}
      title={sla.due_at ? `${sla.target ? TARGET[sla.target] : ''} até ${formatDateTime(sla.due_at)}` : undefined}
    >
      <Icon className="size-3.5 shrink-0" aria-hidden />
      {running && sla.due_at ? (
        <span>
          {sla.state === 'breached' ? 'Estourou ' : 'Vence '}
          {formatRelative(sla.due_at)}
        </span>
      ) : (
        SLA_LABEL[sla.state]
      )}
    </span>
  )
}
