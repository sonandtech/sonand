import { useQuery } from '@tanstack/react-query'
import { Loader2 } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { api } from '@/lib/api'
import { useAuth } from '@/lib/auth'
import type { User } from '@/lib/types'
import { AuthShell } from './AuthShell'
import { passwordProblem } from './password'

export function AcceptInvitePage() {
  const { token = '' } = useParams()
  const navigate = useNavigate()
  const { tenant, startSession } = useAuth()
  const invite = useQuery({
    queryKey: ['invite', token],
    queryFn: () => api<{ email: string; name: string }>(`/auth/invite/${token}`),
    retry: false,
  })
  const [name, setName] = useState<string | null>(null)
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [pending, setPending] = useState(false)

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    const problem = passwordProblem(password) ?? (password !== confirm ? 'As senhas não conferem.' : null)
    if (problem) {
      setError(problem)
      return
    }
    setPending(true)
    setError(null)
    try {
      const s = await api<{ access_token: string; user: User }>(`/auth/invite/${token}`, {
        method: 'POST',
        json: { name: (name ?? invite.data?.name ?? '').trim(), password },
      })
      startSession(s)
      navigate('/tickets', { replace: true })
    } catch (err) {
      setError((err as Error).message)
      setPending(false)
    }
  }

  return (
    <AuthShell company={tenant?.name}>
      <Card>
        <CardHeader>
          <CardTitle>Definir senha</CardTitle>
          <CardDescription>
            {invite.data ? (
              <>
                Acesso de <strong className="text-foreground">{invite.data.email}</strong>.
              </>
            ) : (
              'Complete seu acesso.'
            )}
          </CardDescription>
        </CardHeader>
        <CardContent>
          {invite.isLoading && <Loader2 className="mx-auto animate-spin text-muted-foreground" />}
          {invite.isError && (
            <div className="space-y-3 text-sm">
              <p className="text-destructive">Este link é inválido, já foi usado ou expirou.</p>
              <p className="text-muted-foreground">Peça um novo link ao administrador da sua empresa.</p>
              <Button variant="outline" className="w-full" onClick={() => navigate('/', { replace: true })}>
                Ir para o login
              </Button>
            </div>
          )}
          {invite.data && (
            <form onSubmit={submit} className="space-y-3">
              <div className="space-y-1.5">
                <Label htmlFor="name">Nome</Label>
                <Input id="name" required value={name ?? invite.data.name} onChange={(e) => setName(e.target.value)} />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="new-password">Nova senha</Label>
                <Input
                  id="new-password"
                  type="password"
                  autoComplete="new-password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                />
                <p className="text-xs text-muted-foreground">Mínimo de 10 caracteres, com letras e números ou símbolos.</p>
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="confirm">Confirmar senha</Label>
                <Input
                  id="confirm"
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
              <Button type="submit" className="w-full" disabled={pending}>
                {pending && <Loader2 className="animate-spin" />}
                Salvar e entrar
              </Button>
            </form>
          )}
        </CardContent>
      </Card>
    </AuthShell>
  )
}
