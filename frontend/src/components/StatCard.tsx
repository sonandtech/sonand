import type { LucideIcon } from 'lucide-react'
import { cn } from '@/lib/utils'

/** Cartão de número do topo das páginas; vira filtro quando recebe onClick. */
export function StatCard({
  label,
  value,
  icon: Icon,
  tone = 'text-primary bg-primary/10',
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
        'group flex items-center gap-4 rounded-2xl border bg-card p-5 text-left shadow-xs transition-all duration-300',
        onClick && 'hover:-translate-y-0.5 hover:border-primary/40 hover:shadow-md active:translate-y-0 active:scale-[0.99]',
        active && 'border-primary ring-2 ring-primary/15',
        alert && 'border-red-200 bg-red-50/40',
      )}
    >
      <span className={cn('flex size-11 shrink-0 items-center justify-center rounded-xl transition-transform duration-300 group-hover:scale-110 group-hover:-rotate-6', tone)}>
        <Icon className="size-5 group-hover:animate-pop" />
      </span>
      <span className="min-w-0">
        <span className="block truncate font-display text-[28px] font-semibold tabular-nums leading-tight text-heading">{value ?? '–'}</span>
        <span className="block text-sm text-muted-foreground">{label}</span>
      </span>
    </Comp>
  )
}
