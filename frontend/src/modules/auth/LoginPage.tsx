import { useQuery } from '@tanstack/react-query'
import { Loader2 } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { api } from '@/lib/api'
import { useAuth } from '@/lib/auth'
import { initials } from '@/lib/format'
import { ROLE_LABEL, type Role, type User } from '@/lib/types'
import { AuthShell } from './AuthShell'

const ROLE_ORDER: Role[] = ['funcionario', 'ti', 'admin']

function MicrosoftIcon() {
  return (
    <svg viewBox="0 0 21 21" className="size-4" aria-hidden>
      <path fill="#f25022" d="M1 1h9v9H1z" />
      <path fill="#7fba00" d="M11 1h9v9h-9z" />
      <path fill="#00a4ef" d="M1 11h9v9H1z" />
      <path fill="#ffb900" d="M11 11h9v9h-9z" />
    </svg>
  )
}

export function LoginPage() {
  const { tenant, passwordLogin, microsoftLogin, error } = useAuth()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [pending, setPending] = useState<'password' | 'microsoft' | null>(null)
  const [formError, setFormError] = useState<string | null>(null)

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    setPending('password')
    setFormError(null)
    try {
      await passwordLogin(email.trim(), password)
    } catch (err) {
      setFormError((err as Error).message)
      setPending(null)
    }
  }

  const microsoft = async () => {
    setPending('microsoft')
    try {
      await microsoftLogin()
    } catch (err) {
      setFormError((err as Error).message)
      setPending(null)
    }
  }

  return (
    <AuthShell company={tenant?.name}>
      <Card>
        <CardHeader>
          <CardTitle>Entrar</CardTitle>
          <CardDescription>Acesse a central de TI da sua empresa.</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {tenant?.microsoft && (
            <>
              <Button variant="outline" className="w-full" onClick={microsoft} disabled={pending !== null}>
                {pending === 'microsoft' ? <Loader2 className="animate-spin" /> : <MicrosoftIcon />}
                Entrar com Microsoft
              </Button>
              <div className="flex items-center gap-3 text-xs text-muted-foreground">
                <span className="h-px flex-1 bg-border" />
                ou com e-mail
                <span className="h-px flex-1 bg-border" />
              </div>
            </>
          )}
          <form onSubmit={submit} className="space-y-3">
            <div className="space-y-1.5">
              <Label htmlFor="email">E-mail</Label>
              <Input
                id="email"
                type="email"
                autoComplete="username"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="password">Senha</Label>
              <Input
                id="password"
                type="password"
                autoComplete="current-password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />
            </div>
            {(formError || error) && (
              <p role="alert" className="text-sm text-destructive">
                {formError || error}
              </p>
            )}
            <Button type="submit" className="w-full" disabled={pending !== null}>
              {pending === 'password' && <Loader2 className="animate-spin" />}
              Entrar
            </Button>
          </form>
          <p className="text-center text-xs text-muted-foreground">
            Sem acesso ou esqueceu a senha? Peça um link ao administrador da sua empresa.
          </p>
        </CardContent>
      </Card>
      {tenant?.dev_login && <DevLogin />}
    </AuthShell>
  )
}

function DevLogin() {
  const { devLogin } = useAuth()
  const [pending, setPending] = useState<number | null>(null)
  const { data: users, isLoading } = useQuery({
    queryKey: ['dev-users'],
    queryFn: () => api<User[]>('/auth/dev-users'),
  })

  const login = async (id: number) => {
    setPending(id)
    try {
      await devLogin(id)
    } catch {
      setPending(null)
    }
  }

  return (
    <Card className="border-dashed">
      <CardHeader>
        <CardTitle className="text-base">Login de desenvolvimento</CardTitle>
        <CardDescription>Simula o acesso sem senha (DEV_LOGIN=true). Desativado em produção.</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {isLoading && <Loader2 className="mx-auto animate-spin text-muted-foreground" />}
        {users && users.length === 0 && (
          <p className="text-sm text-muted-foreground">
            Nenhum usuário nesta empresa. Rode <code className="rounded bg-muted px-1">python -m app.seed</code> no backend.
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
