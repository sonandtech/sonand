import { useQuery } from '@tanstack/react-query'
import { Loader2 } from 'lucide-react'
import { useState } from 'react'
import { toast } from 'sonner'
import { Logo } from '@/components/layout/Logo'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { api } from '@/lib/api'
import { useAuth } from '@/lib/auth'
import { initials } from '@/lib/format'
import { ROLE_LABEL, type Role, type User } from '@/lib/types'

const ROLE_ORDER: Role[] = ['funcionario', 'ti', 'admin']

export function LoginPage() {
  const { mode, devLogin, oidcLogin, error } = useAuth()

  return (
    <div className="flex min-h-svh items-center justify-center bg-gradient-to-br from-background via-background to-accent/60 p-4">
      <div className="w-full max-w-md space-y-6">
        <div className="flex justify-center">
          <Logo />
        </div>
        {mode === 'oidc' ? (
          <Card>
            <CardHeader>
              <CardTitle>Entrar</CardTitle>
              <CardDescription>Use sua conta corporativa Microsoft.</CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              {error && <p className="text-sm text-destructive">{error}</p>}
              <Button className="w-full" onClick={() => oidcLogin()}>
                Entrar com Microsoft
              </Button>
            </CardContent>
          </Card>
        ) : (
          <DevLogin onLogin={devLogin} />
        )}
      </div>
    </div>
  )
}

function DevLogin({ onLogin }: { onLogin: (id: number) => Promise<void> }) {
  const [pending, setPending] = useState<number | null>(null)
  const { data: users, isLoading } = useQuery({
    queryKey: ['dev-users'],
    queryFn: () => api<User[]>('/auth/dev-users'),
  })

  const login = async (id: number) => {
    setPending(id)
    try {
      await onLogin(id)
    } catch (e) {
      toast.error((e as Error).message)
      setPending(null)
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Login de desenvolvimento</CardTitle>
        <CardDescription>Escolha um usuário para simular o acesso (AUTH_MODE=dev).</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {isLoading && <Loader2 className="mx-auto animate-spin text-muted-foreground" />}
        {users && users.length === 0 && (
          <p className="text-sm text-muted-foreground">
            Nenhum usuário cadastrado. Rode <code className="rounded bg-muted px-1">python -m app.seed</code> no backend.
          </p>
        )}
        {ROLE_ORDER.map((role) => {
          const group = users?.filter((u) => u.role === role) ?? []
          if (!group.length) return null
          return (
            <div key={role} className="space-y-1.5">
              <div className="text-xs font-medium tracking-wide text-muted-foreground uppercase">{ROLE_LABEL[role]}</div>
              {group.map((u) => (
                <button
                  key={u.id}
                  onClick={() => login(u.id)}
                  disabled={pending !== null}
                  className="flex w-full items-center gap-3 rounded-lg border bg-card px-3 py-2 text-left transition-colors hover:border-primary/40 hover:bg-accent disabled:opacity-60"
                >
                  <span className="flex size-8 items-center justify-center rounded-full bg-secondary text-xs font-semibold">
                    {initials(u.name)}
                  </span>
                  <span className="flex-1 text-sm">
                    <span className="block font-medium">{u.name}</span>
                    <span className="block text-xs text-muted-foreground">{u.email}</span>
                  </span>
                  {pending === u.id && <Loader2 className="size-4 animate-spin" />}
                </button>
              ))}
            </div>
          )
        })}
      </CardContent>
    </Card>
  )
}
