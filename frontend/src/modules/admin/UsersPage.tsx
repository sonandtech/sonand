import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Check, Copy, Link2, Loader2, UserPlus } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { toast } from 'sonner'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Skeleton } from '@/components/ui/skeleton'
import { Switch } from '@/components/ui/switch'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { api } from '@/lib/api'
import { useCurrentUser } from '@/lib/auth'
import { formatDateTime } from '@/lib/format'
import { ROLE_LABEL, type Invite, type Role, type User } from '@/lib/types'
import { Link } from 'react-router-dom'
import { useDepartmentsAdmin } from '@/modules/setores/api'

const STATUS: Record<User['status'], { label: string; className: string }> = {
  active: { label: 'Ativo', className: 'bg-emerald-50 text-emerald-700 border-emerald-200' },
  invited: { label: 'Convite pendente', className: 'bg-amber-50 text-amber-800 border-amber-200' },
  inactive: { label: 'Desativado', className: 'bg-muted text-muted-foreground' },
}

/** Mostra um link de convite/redefinição para o admin copiar e enviar. */
export function InviteLink({ invite, onClose }: { invite: Invite; onClose: () => void }) {
  const [copied, setCopied] = useState(false)
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(invite.invite_url)
      setCopied(true)
    } catch {
      toast.error('Não foi possível copiar. Selecione o link e copie manualmente.')
    }
  }
  return (
    <div className="space-y-2 rounded-lg border border-primary/30 bg-accent/50 p-3">
      <p className="text-sm">
        {invite.emailed ? (
          <>
            Enviamos o link por e-mail para <strong>{invite.user.email}</strong>. Se preferir, copie e envie você mesmo.
          </>
        ) : (
          <>
            Envie este link para <strong>{invite.user.email}</strong>.
          </>
        )}{' '}
        Ele define a senha e vale até {formatDateTime(invite.expires_at)}.
      </p>
      <div className="flex gap-2">
        <Input readOnly value={invite.invite_url} onFocus={(e) => e.target.select()} aria-label="Link de convite" />
        <Button type="button" variant="outline" onClick={copy}>
          {copied ? <Check /> : <Copy />}
          {copied ? 'Copiado' : 'Copiar'}
        </Button>
      </div>
      <Button type="button" variant="ghost" size="sm" onClick={onClose}>
        Fechar
      </Button>
    </div>
  )
}

function InviteForm({ onInvited, disabled }: { onInvited: (i: Invite) => void; disabled?: boolean }) {
  const qc = useQueryClient()
  const [email, setEmail] = useState('')
  const [name, setName] = useState('')
  const [role, setRole] = useState<Role>('funcionario')
  const invite = useMutation({
    mutationFn: () => api<Invite>('/users', { method: 'POST', json: { email: email.trim(), name: name.trim(), role } }),
    onSuccess: (inv) => {
      qc.invalidateQueries({ queryKey: ['users'] })
      setEmail('')
      setName('')
      setRole('funcionario')
      onInvited(inv)
    },
    onError: (e) => toast.error(e.message),
  })
  const submit = (e: FormEvent) => {
    e.preventDefault()
    invite.mutate()
  }
  return (
    <form onSubmit={submit} className="grid gap-3 sm:grid-cols-[1fr_1fr_11rem_auto] sm:items-end">
      <div className="space-y-1.5">
        <Label htmlFor="inv-name">Nome</Label>
        <Input id="inv-name" required value={name} onChange={(e) => setName(e.target.value)} />
      </div>
      <div className="space-y-1.5">
        <Label htmlFor="inv-email">E-mail</Label>
        <Input id="inv-email" type="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
      </div>
      <div className="space-y-1.5">
        <Label>Perfil</Label>
        <Select value={role} onValueChange={(v) => setRole(v as Role)}>
          <SelectTrigger aria-label="Perfil do convidado">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            {(Object.keys(ROLE_LABEL) as Role[]).map((r) => (
              <SelectItem key={r} value={r}>
                {ROLE_LABEL[r]}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>
      <Button type="submit" disabled={invite.isPending || disabled} title={disabled ? 'Sem licenças disponíveis' : undefined}>
        {invite.isPending ? <Loader2 className="animate-spin" /> : <UserPlus />}
        Convidar
      </Button>
    </form>
  )
}

interface Seats {
  limit: number | null
  used: number
  available: number | null
  exceeded: boolean
}

function SeatsSummary({ seats }: { seats: Seats }) {
  if (seats.limit === null) {
    return <p className="text-sm text-muted-foreground">{seats.used} usuários em uso · plano sem limite de usuários.</p>
  }
  const pct = seats.limit === 0 ? 100 : Math.min(100, (seats.used / seats.limit) * 100)
  const full = seats.available === 0
  return (
    <div className="space-y-1.5">
      <div className="flex flex-wrap items-baseline justify-between gap-2 text-sm">
        <span>
          <strong>{seats.used}</strong> de <strong>{seats.limit}</strong> licenças em uso
          <span className="text-muted-foreground"> · 1 administrador incluso</span>
        </span>
        <span className={seats.exceeded || full ? 'font-medium text-destructive' : 'text-muted-foreground'}>
          {seats.exceeded
            ? 'Acima do contratado'
            : full
              ? 'Sem vagas: desative alguém ou fale com a Sonand'
              : `${seats.available} disponíve${seats.available === 1 ? 'l' : 'is'}`}
        </span>
      </div>
      <div className="h-2 overflow-hidden rounded-full bg-muted" role="progressbar" aria-valuenow={seats.used} aria-valuemax={seats.limit}>
        <div className={`h-full rounded-full ${seats.exceeded || full ? 'bg-destructive' : 'bg-primary'}`} style={{ width: `${pct}%` }} />
      </div>
      <p className="text-xs text-muted-foreground">Ativos e convites pendentes ocupam vaga; usuários desativados não.</p>
    </div>
  )
}

export function UsersPage() {
  const me = useCurrentUser()
  const qc = useQueryClient()
  const [link, setLink] = useState<Invite | null>(null)
  const { data: seats } = useQuery({ queryKey: ['users', 'seats'], queryFn: () => api<Seats>('/users/seats') })
  const noSeats = seats?.available === 0
  const { data: users, isLoading } = useQuery({ queryKey: ['users', 'all'], queryFn: () => api<User[]>('/users') })
  const { data: deps } = useDepartmentsAdmin()
  const depsOf = (id: number) => (deps ?? []).filter((d) => d.member_ids.includes(id))
  const update = useMutation({
    mutationFn: ({ id, ...data }: { id: number; role?: Role; is_active?: boolean }) =>
      api<User>(`/users/${id}`, { method: 'PATCH', json: data }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['users'] })
      toast.success('Usuário atualizado')
    },
    onError: (e) => toast.error(e.message),
  })
  const reissue = useMutation({
    mutationFn: (id: number) => api<Invite>(`/users/${id}/invite`, { method: 'POST' }),
    onSuccess: (inv) => {
      qc.invalidateQueries({ queryKey: ['users'] })
      setLink(inv)
    },
    onError: (e) => toast.error(e.message),
  })

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-3xl font-semibold">Usuários</h1>
        <p className="text-sm text-muted-foreground">
          Convide pessoas da sua empresa e defina o perfil de acesso. Quem entra com Microsoft é cadastrado no primeiro
          acesso.
        </p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">Convidar usuário</CardTitle>
          <CardDescription>Um link para definir a senha é gerado para você enviar à pessoa.</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {seats && <SeatsSummary seats={seats} />}
          <InviteForm onInvited={setLink} disabled={noSeats} />
          {link && <InviteLink invite={link} onClose={() => setLink(null)} />}
        </CardContent>
      </Card>

      <div className="rounded-xl border bg-card shadow-xs">
        <Table>
          <TableHeader>
            <TableRow className="hover:bg-transparent">
              <TableHead>Nome</TableHead>
              <TableHead>Situação</TableHead>
              <TableHead>Perfil</TableHead>
              <TableHead className="hidden lg:table-cell">Setores</TableHead>
              <TableHead>Ativo</TableHead>
              <TableHead className="hidden md:table-cell">Cadastrado em</TableHead>
              <TableHead className="text-right">Acesso</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {isLoading && (
              <TableRow>
                <TableCell colSpan={7}>
                  <Skeleton className="h-5 w-full" />
                </TableCell>
              </TableRow>
            )}
            {users?.map((u) => {
              const self = u.id === me.id
              const st = STATUS[u.status]
              return (
                <TableRow key={u.id}>
                  <TableCell>
                    <div className="font-medium">{u.name}</div>
                    <div className="text-xs text-muted-foreground">{u.email}</div>
                  </TableCell>
                  <TableCell>
                    <Badge variant="outline" className={st.className}>
                      {st.label}
                    </Badge>
                  </TableCell>
                  <TableCell className="w-44">
                    <Select
                      value={u.role}
                      disabled={self || update.isPending}
                      onValueChange={(v) => update.mutate({ id: u.id, role: v as Role })}
                    >
                      <SelectTrigger aria-label={`Perfil de ${u.name}`}>
                        <SelectValue />
                      </SelectTrigger>
                      <SelectContent>
                        {(Object.keys(ROLE_LABEL) as Role[]).map((r) => (
                          <SelectItem key={r} value={r}>
                            {ROLE_LABEL[r]}
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                  </TableCell>
                  <TableCell className="hidden lg:table-cell">
                    {u.role === 'admin' ? (
                      <span className="text-xs text-muted-foreground">Todos</span>
                    ) : u.role === 'ti' ? (
                      <Link to="/admin/setores" className="flex flex-wrap gap-1" title="Editar em Setores">
                        {depsOf(u.id).length ? (
                          depsOf(u.id).map((d) => (
                            <Badge key={d.id} variant="secondary">
                              {d.name}
                            </Badge>
                          ))
                        ) : (
                          <span className="text-xs text-amber-700">Sem setor</span>
                        )}
                      </Link>
                    ) : (
                      <span className="text-xs text-muted-foreground">—</span>
                    )}
                  </TableCell>
                  <TableCell>
                    <Switch
                      checked={u.is_active}
                      disabled={self || update.isPending}
                      onCheckedChange={(v) => update.mutate({ id: u.id, is_active: v })}
                      aria-label={`Ativar ${u.name}`}
                    />
                  </TableCell>
                  <TableCell className="hidden text-muted-foreground md:table-cell">{formatDateTime(u.created_at)}</TableCell>
                  <TableCell className="text-right">
                    {u.is_active && !self && (
                      <Button
                        variant="ghost"
                        size="sm"
                        disabled={reissue.isPending}
                        onClick={() => reissue.mutate(u.id)}
                        title={u.status === 'invited' ? 'Gerar novo link de convite' : 'Gerar link para redefinir a senha'}
                      >
                        <Link2 />
                        {u.status === 'invited' ? 'Reenviar convite' : 'Redefinir senha'}
                      </Button>
                    )}
                  </TableCell>
                </TableRow>
              )
            })}
          </TableBody>
        </Table>
      </div>
    </div>
  )
}
