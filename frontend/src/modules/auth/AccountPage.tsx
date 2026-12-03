import { Loader2, LogOut, ShieldCheck } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { toast } from 'sonner'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { api } from '@/lib/api'
import { useAuth, useCurrentUser } from '@/lib/auth'
import { ROLE_LABEL, type User } from '@/lib/types'
import { passwordProblem } from './password'

function ChangePassword() {
  const { startSession } = useAuth()
  const [current, setCurrent] = useState('')
  const [next, setNext] = useState('')
  const [confirm, setConfirm] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [pending, setPending] = useState(false)

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    const problem = passwordProblem(next) ?? (next !== confirm ? 'As senhas não conferem.' : null)
    if (problem) {
      setError(problem)
      return
    }
    setPending(true)
    setError(null)
    try {
      const s = await api<{ access_token: string; user: User }>('/auth/password', {
        method: 'POST',
        json: { current_password: current, new_password: next },
      })
      startSession(s) // a sessão atual é renovada; as outras são encerradas
      setCurrent('')
      setNext('')
      setConfirm('')
      toast.success('Senha alterada. Outros dispositivos foram desconectados.')
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setPending(false)
    }
  }

  return (
    <form onSubmit={submit} className="max-w-sm space-y-3">
      <div className="space-y-1.5">
        <Label htmlFor="cur-pw">Senha atual</Label>
        <Input
          id="cur-pw"
          type="password"
          autoComplete="current-password"
          required
          value={current}
          onChange={(e) => setCurrent(e.target.value)}
        />
      </div>
      <div className="space-y-1.5">
        <Label htmlFor="new-pw">Nova senha</Label>
        <Input
          id="new-pw"
          type="password"
          autoComplete="new-password"
          required
          value={next}
          onChange={(e) => setNext(e.target.value)}
        />
        <p className="text-xs text-muted-foreground">Mínimo de 10 caracteres, com letras e números ou símbolos.</p>
      </div>
      <div className="space-y-1.5">
        <Label htmlFor="confirm-pw">Confirmar nova senha</Label>
        <Input
          id="confirm-pw"
          type="password"
          autoComplete="new-password"
          required
          value={confirm}
          onChange={(e) => setConfirm(e.target.value)}
        />
      </div>
      {error && (
        <p role="alert" className="text-sm text-destructive">
          {error}
        </p>
      )}
      <Button type="submit" disabled={pending}>
        {pending && <Loader2 className="animate-spin" />}
        Alterar senha
      </Button>
    </form>
  )
}

export function AccountPage() {
  const user = useCurrentUser()
  const { tenant, logout } = useAuth()
  const [pending, setPending] = useState(false)

  const logoutAll = async () => {
    if (!window.confirm('Encerrar a sessão em todos os dispositivos, inclusive neste?')) return
    setPending(true)
    try {
      await api('/auth/logout-all', { method: 'POST' })
      logout()
    } catch (err) {
      toast.error((err as Error).message)
      setPending(false)
    }
  }

  return (
    <div className="max-w-3xl space-y-5">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Minha conta</h1>
        <p className="text-sm text-muted-foreground">Seus dados de acesso em {tenant?.name}.</p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">Perfil</CardTitle>
        </CardHeader>
        <CardContent>
          <dl className="grid gap-x-6 gap-y-3 text-sm sm:grid-cols-[10rem_1fr]">
            <dt className="text-muted-foreground">Nome</dt>
            <dd className="font-medium">{user.name}</dd>
            <dt className="text-muted-foreground">E-mail</dt>
            <dd>{user.email}</dd>
            <dt className="text-muted-foreground">Perfil de acesso</dt>
            <dd>{ROLE_LABEL[user.role]}</dd>
            <dt className="text-muted-foreground">Forma de entrada</dt>
            <dd>
              {[user.has_password && 'E-mail e senha', user.microsoft && 'Microsoft'].filter(Boolean).join(' e ') || '—'}
            </dd>
          </dl>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">Senha</CardTitle>
          <CardDescription>
            {user.has_password
              ? 'Ao trocar a senha, as sessões abertas em outros dispositivos são encerradas.'
              : 'Você entra com a conta Microsoft da sua empresa; a senha é gerenciada por ela.'}
          </CardDescription>
        </CardHeader>
        {user.has_password && (
          <CardContent>
            <ChangePassword />
          </CardContent>
        )}
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-base">
            <ShieldCheck className="size-4 text-primary" /> Sessões
          </CardTitle>
          <CardDescription>
            Esqueceu a sessão aberta em outro computador? Encerre todas e entre de novo só onde precisar.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <Button variant="outline" onClick={logoutAll} disabled={pending}>
            {pending ? <Loader2 className="animate-spin" /> : <LogOut />}
            Sair de todos os dispositivos
          </Button>
        </CardContent>
      </Card>
    </div>
  )
}
