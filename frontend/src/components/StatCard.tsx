import type { LucideIcon } from 'lucide-react'
import { cn } from '@/lib/utils'

/** Cartão de número do topo das páginas; vira filtro quando recebe onClick. */
export function StatCard({
  label,
  value,
  icon: Icon,
  tone = 'text-teal-700 bg-teal-50',
  active,
  onClick,
  alert,
}: {
  label: string
  value: number | string | undefined
  icon: LucideIcon
  tone?: string
  active?: boolean
  onClick?: () => void
  alert?: boolean
}) {
  const Comp = onClick ? 'button' : 'div'
  return (
    <Comp
      type={onClick ? 'button' : undefined}
      onClick={onClick}
      aria-pressed={onClick ? !!active : undefined}
      className={cn(
        'flex items-center gap-3 rounded-xl border bg-card p-4 text-left shadow-xs',
        onClick && 'transition-colors hover:border-primary/40',
        active && 'border-primary ring-2 ring-primary/15',
        alert && 'border-red-200 bg-red-50/40',
      )}
    >
      <span className={cn('flex size-10 shrink-0 items-center justify-center rounded-lg', tone)}>
        <Icon className="size-5" />
      </span>
      <span className="min-w-0">
        <span className="block truncate text-2xl font-semibold tabular-nums leading-tight">{value ?? '–'}</span>
        <span className="block text-sm text-muted-foreground">{label}</span>
      </span>
    </Comp>
  )
}
