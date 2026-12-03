export function Logo({ className = '' }: { className?: string }) {
  return (
    <span className={`inline-flex items-center gap-2.5 ${className}`}>
      <svg viewBox="0 0 32 32" className="size-8" aria-hidden>
        <rect width="32" height="32" rx="7" fill="currentColor" className="text-primary" />
        <path
          d="M21 11.5c-1-1.4-2.8-2.2-4.9-2.2-3 0-5 1.6-5 3.9 0 5 9.6 2.9 9.6 7 0 1.4-1.5 2.4-3.9 2.4-2.1 0-3.9-.9-5-2.4"
          fill="none"
          stroke="#fff"
          strokeWidth="2.6"
          strokeLinecap="round"
        />
      </svg>
      <span className="leading-tight">
        <span className="block text-base font-semibold tracking-tight">Sonand</span>
        <span className="block text-[11px] tracking-wide uppercase opacity-70">Central de TI</span>
      </span>
    </span>
  )
}
