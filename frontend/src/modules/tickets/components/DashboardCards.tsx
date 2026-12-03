import { CheckCircle2, CircleAlert, CircleDot, Clock, Hourglass } from 'lucide-react'
import { cn } from '@/lib/utils'
import { useDashboard } from '../api'
import type { Status } from '../types'

const CARDS: { key: 'open' | 'in_progress' | 'waiting_user' | 'resolved_today'; label: string; status: Status; icon: typeof Clock; tone: string }[] = [
  { key: 'open', label: 'Abertos', status: 'open', icon: CircleDot, tone: 'text-sky-700 bg-sky-50' },
  { key: 'in_progress', label: 'Em andamento', status: 'in_progress', icon: Clock, tone: 'text-primary bg-primary/10' },
  { key: 'waiting_user', label: 'Aguardando usuário', status: 'waiting_user', icon: Hourglass, tone: 'text-amber-700 bg-amber-50' },
  { key: 'resolved_today', label: 'Resolvidos hoje', status: 'resolved', icon: CheckCircle2, tone: 'text-emerald-700 bg-emerald-50' },
]

export function DashboardCards({
  active,
  onSelect,
  slaActive,
  onSlaSelect,
}: {
  active?: Status
  onSelect: (s: Status | undefined) => void
  slaActive: boolean
  onSlaSelect: (on: boolean) => void
}) {
  const { data } = useDashboard(true)
  return (
    <div className="grid grid-cols-1 gap-4 @xs:grid-cols-2 @2xl:grid-cols-3 @5xl:grid-cols-5">
      {CARDS.map(({ key, label, status, icon: Icon, tone }) => {
        const selected = active === status
        return (
          <button
            key={key}
            type="button"
            onClick={() => onSelect(selected ? undefined : status)}
            aria-pressed={selected}
            className={cn(
              'group flex items-center gap-4 rounded-2xl border bg-card p-5 text-left shadow-xs transition-all duration-300 hover:-translate-y-0.5 hover:border-primary/40 hover:shadow-md active:translate-y-0 active:scale-[0.99]',
              selected && 'border-primary ring-2 ring-primary/15',
            )}
          >
            <span className={cn('flex size-11 shrink-0 items-center justify-center rounded-xl transition-transform duration-300 group-hover:scale-110 group-hover:-rotate-6', tone)}>
              <Icon className="size-5 group-hover:animate-pop" />
            </span>
            <span>
              <span className="block font-display text-[28px] font-semibold tabular-nums leading-tight text-heading">{data ? data[key] : '–'}</span>
              <span className="block text-sm text-muted-foreground">{label}</span>
            </span>
          </button>
        )
      })}
      <button
        type="button"
        onClick={() => onSlaSelect(!slaActive)}
        aria-pressed={slaActive}
        className={cn(
          'group flex items-center gap-4 rounded-2xl border bg-card p-5 text-left shadow-xs transition-all duration-300 hover:-translate-y-0.5 hover:border-red-300 hover:shadow-md active:translate-y-0 active:scale-[0.99]',
          slaActive && 'border-red-500 ring-2 ring-red-500/15',
          (data?.sla_breached ?? 0) > 0 && 'border-red-200 bg-red-50/40',
        )}
      >
        <span className="flex size-11 shrink-0 items-center justify-center rounded-xl bg-red-50 text-red-700 transition-transform duration-300 group-hover:scale-110 group-hover:-rotate-6">
          <CircleAlert className="size-5 group-hover:animate-wiggle" />
        </span>
        <span>
          <span className="block font-display text-[28px] leading-tight font-semibold tabular-nums text-heading">{data ? data.sla_breached : '–'}</span>
          <span className="block text-sm text-muted-foreground">
            SLA estourado
            {data && data.sla_due_soon > 0 && <span className="text-amber-700"> · {data.sla_due_soon} vencendo</span>}
          </span>
        </span>
      </button>
    </div>
  )
}
