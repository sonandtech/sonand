import type { ReactNode } from 'react'
import { Logo } from '@/components/layout/Logo'

/** Moldura das telas públicas (login, convite, avisos). */
export function AuthShell({ company, children }: { company?: string | null; children: ReactNode }) {
  return (
    <div className="flex min-h-svh items-center justify-center bg-gradient-to-br from-background via-background to-accent/60 p-4">
      <div className="w-full max-w-md space-y-6">
        <div className="flex flex-col items-center gap-3">
          <Logo />
          {company && (
            <span className="rounded-full border bg-card px-3 py-1 text-sm font-medium text-foreground shadow-xs">
              {company}
            </span>
          )}
        </div>
        {children}
      </div>
    </div>
  )
}
