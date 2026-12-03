import { CheckCircle2, CircleDot, Clock, Hourglass } from 'lucide-react'
import { cn } from '@/lib/utils'
import { useDashboard } from '../api'
import type { Status } from '../types'

const CARDS: { key: 'open' | 'in_progress' | 'waiting_user' | 'resolved_today'; label: string; status: Status; icon: typeof Clock; tone: string }[] = [
  { key: 'open', label: 'Abertos', status: 'open', icon: CircleDot, tone: 'text-sky-700 bg-sky-50' },
  { key: 'in_progress', label: 'Em andamento', status: 'in_progress', icon: Clock, tone: 'text-teal-700 bg-teal-50' },
  { key: 'waiting_user', label: 'Aguardando usuário', status: 'waiting_user', icon: Hourglass, tone: 'text-amber-700 bg-amber-50' },
  { key: 'resolved_today', label: 'Resolvidos hoje', status: 'resolved', icon: CheckCircle2, tone: 'text-emerald-700 bg-emerald-50' },
]

export function DashboardCards({ active, onSelect }: { active?: Status; onSelect: (s: Status | undefined) => void }) {
  const { data } = useDashboard(true)
  return (
    <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
      {CARDS.map(({ key, label, status, icon: Icon, tone }) => {
        const selected = active === status
        return (
          <button
            key={key}
            type="button"
            onClick={() => onSelect(selected ? undefined : status)}
            aria-pressed={selected}
            className={cn(
              'flex items-center gap-3 rounded-xl border bg-card p-4 text-left shadow-xs transition-colors hover:border-primary/40',
              selected && 'border-primary ring-2 ring-primary/15',
            )}
          >
            <span className={cn('flex size-10 shrink-0 items-center justify-center rounded-lg', tone)}>
              <Icon className="size-5" />
            </span>
            <span>
              <span className="block text-2xl font-semibold tabular-nums leading-tight">{data ? data[key] : '–'}</span>
              <span className="block text-sm text-muted-foreground">{label}</span>
            </span>
          </button>
        )
      })}
    </div>
  )
}
