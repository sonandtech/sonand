import { cn } from '@/lib/utils'

/** Símbolo da Sonand: dois quadrados que se encontram (TI + pessoas). */
export function LogoMark({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 32" className={cn('size-8 shrink-0', className)} aria-hidden>
      <rect x="2" y="2" width="18" height="18" rx="6" fill="var(--primary)" className="origin-[11px_11px] transition-transform duration-500 group-hover/logo:-rotate-6" />
      <rect
        x="12"
        y="12"
        width="18"
        height="18"
        rx="6"
        fill="var(--coral)"
        fillOpacity="0.9"
        className="origin-[21px_21px] transition-transform duration-500 group-hover/logo:translate-x-[-1px] group-hover/logo:translate-y-[-1px] group-hover/logo:rotate-6"
      />
    </svg>
  )
}

export function Logo({ className, subtitle = true }: { className?: string; subtitle?: boolean }) {
  return (
    <span className={cn('group/logo inline-flex items-center gap-2.5', className)}>
      <LogoMark />
      <span className="leading-none">
        <span className="block font-display text-[22px] font-semibold tracking-tight text-heading">sonand</span>
        {subtitle && <span className="mt-1 block text-[10.5px] font-medium tracking-[0.12em] text-muted-foreground uppercase">Central de TI</span>}
      </span>
    </span>
  )
}
