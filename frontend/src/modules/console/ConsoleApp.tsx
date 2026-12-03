import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Building2, Check, Copy, ExternalLink, Loader2, LogOut, Plus } from 'lucide-react'
import { useCallback, useEffect, useState, type ChangeEvent, type FormEvent } from 'react'
import { toast } from 'sonner'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Skeleton } from '@/components/ui/skeleton'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { api, configureApi } from '@/lib/api'
import { formatDateTime } from '@/lib/format'
import { AuthShell } from '@/modules/auth/AuthShell'
import { Logo } from '@/components/layout/Logo'
import { seatsLabel, type Company, type CompanyCreated, type PlatformUser } from './types'

const TOKEN_KEY = 'sonand.platformToken'
let token: string | null = (() => {
  try {
    return localStorage.getItem(TOKEN_KEY)
  } catch {
    return null
  }
})()

function setToken(t: string | null) {
  token = t
  try {
    if (t) localStorage.setItem(TOKEN_KEY, t)
    else localStorage.removeItem(TOKEN_KEY)
  } catch {
    /* ignore */
  }
}

/** Console Sonand: gestão das empresas clientes. Não tem acesso aos dados das empresas. */
export function ConsoleApp() {
  const qc = useQueryClient()
  const [user, setUser] = useState<PlatformUser | null>(null)
  const [ready, setReady] = useState(!token)

  const logout = useCallback(() => {
    setToken(null)
    setUser(null)
    qc.clear()
  }, [qc])

  useEffect(() => {
    configureApi({ getToken: async () => token, onUnauthorized: logout })
    if (!token) return
    api<PlatformUser>('/platform/me')
      .then(setUser)
      .catch(() => logout())
      .finally(() => setReady(true))
  }, [logout])

  if (!ready) {
    return (
      <div className="flex min-h-svh items-center justify-center">
        <Loader2 className="size-6 animate-spin text-primary" />
      </div>
    )
  }
  if (!user) return <ConsoleLogin onLogin={setUser} />
  return <Companies user={user} onLogout={logout} />
}

function ConsoleLogin({ onLogin }: { onLogin: (u: PlatformUser) => void }) {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [pending, setPending] = useState(false)
  const submit = async (e: FormEvent) => {
    e.preventDefault()
    setPending(true)
    setError(null)
    try {
      const r = await api<{ access_token: string; user: PlatformUser }>('/platform/login', {
        method: 'POST',
        json: { email: email.trim(), password },
      })
      setToken(r.access_token)
      onLogin(r.user)
    } catch (err) {
      setError((err as Error).message)
      setPending(false)
    }
  }
  return (
    <AuthShell company="Console Sonand">
      <Card>
        <CardHeader>
          <CardTitle>Entrar no console</CardTitle>
          <CardDescription>Acesso restrito à equipe Sonand.</CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={submit} className="space-y-3">
            <div className="space-y-1.5">
              <Label htmlFor="c-email">E-mail</Label>
              <Input id="c-email" type="email" autoComplete="username" required value={email} onChange={(e) => setEmail(e.target.value)} />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="c-password">Senha</Label>
              <Input
                id="c-password"
                type="password"
                autoComplete="current-password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />
            </div>
            {error && (
              <p role="alert" className="text-sm text-destructive">
                {error}
              </p>
            )}
            <Button type="submit" className="w-full" disabled={pending}>
              {pending && <Loader2 className="animate-spin" />}
              Entrar
            </Button>
          </form>
        </CardContent>
      </Card>
    </AuthShell>
  )
}

function CopyLink({ url, label }: { url: string; label: string }) {
  const [copied, setCopied] = useState(false)
  return (
    <div className="flex gap-2">
      <Input readOnly value={url} onFocus={(e) => e.target.select()} aria-label={label} />
      <Button
        type="button"
        variant="outline"
        onClick={() =>
          navigator.clipboard.writeText(url).then(
            () => setCopied(true),
            () => toast.error('Não foi possível copiar.'),
          )
        }
      >
        {copied ? <Check /> : <Copy />}
        {copied ? 'Copiado' : 'Copiar'}
      </Button>
    </div>
  )
}

const slugify = (s: string) =>
  s
    .normalize('NFD')
    .replace(/[̀-ͯ]/g, '')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '')
    .slice(0, 40)

function CreateCompany({ onDone }: { onDone: () => void }) {
  const qc = useQueryClient()
  const [form, setForm] = useState({
    name: '',
    slug: '',
    ticket_prefix: '',
    entra_tenant_id: '',
    max_users: '',
    admin_name: '',
    admin_email: '',
  })
  const [slugTouched, setSlugTouched] = useState(false)
  const [created, setCreated] = useState<CompanyCreated | null>(null)
  const set = (k: keyof typeof form) => (e: ChangeEvent<HTMLInputElement>) => {
    const v = e.target.value
    setForm((f) => ({ ...f, [k]: v, ...(k === 'name' && !slugTouched ? { slug: slugify(v) } : {}) }))
    if (k === 'slug') setSlugTouched(true)
  }
  const create = useMutation({
    mutationFn: () =>
      api<CompanyCreated>('/platform/tenants', {
        method: 'POST',
        json: {
          ...form,
          ticket_prefix: form.ticket_prefix || null,
          entra_tenant_id: form.entra_tenant_id || null,
          max_users: form.max_users === '' ? null : Number(form.max_users),
        },
      }),
    onSuccess: (r) => {
      qc.invalidateQueries({ queryKey: ['platform', 'tenants'] })
      setCreated(r)
    },
    onError: (e) => toast.error(e.message),
  })

  if (created) {
    return (
      <div className="space-y-3">
        <p className="text-sm">
          <strong>{created.tenant.name}</strong> criada em{' '}
          <a href={created.tenant.url} className="text-primary underline" target="_blank" rel="noreferrer">
            {created.tenant.url}
          </a>
          .{' '}
          {created.emailed
            ? "Enviamos o convite por e-mail ao administrador; o link também está abaixo (válido por 72h):"
            : 'Envie ao administrador da empresa o link abaixo para ele definir a senha (válido por 72h):'}
        </p>
        <CopyLink url={created.admin_invite_url} label="Link de convite do administrador" />
        <Button variant="ghost" onClick={onDone}>
          Concluir
        </Button>
      </div>
    )
  }

  const field = (k: keyof typeof form, label: string, opts: { required?: boolean; hint?: string; type?: string } = {}) => (
    <div className="space-y-1.5">
      <Label htmlFor={`f-${k}`}>{label}</Label>
      <Input
        id={`f-${k}`}
        type={opts.type ?? 'text'}
        min={opts.type === 'number' ? 0 : undefined}
        required={opts.required}
        value={form[k]}
        onChange={set(k)}
      />
      {opts.hint && <p className="text-xs text-muted-foreground">{opts.hint}</p>}
    </div>
  )
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault()
        create.mutate()
      }}
      className="space-y-4"
    >
      <div className="grid gap-3 sm:grid-cols-2">
        {field('name', 'Nome da empresa', { required: true })}
        {field('slug', 'Endereço', { required: true, hint: `${form.slug || 'empresa'}.${window.location.host.replace(/^admin\./, '')}` })}
        {field('ticket_prefix', 'Prefixo dos chamados', { hint: 'Opcional, 2 a 6 letras (ex.: ACM). Padrão: início do endereço.' })}
        {field('entra_tenant_id', 'ID do diretório Microsoft', { hint: 'Opcional. Habilita "Entrar com Microsoft" para esta empresa.' })}
        {field('max_users', 'Usuários contratados', {
          type: 'number',
          hint: 'Além de 1 administrador incluso. Vazio = sem limite.',
        })}
        {field('admin_name', 'Nome do administrador', { required: true })}
        {field('admin_email', 'E-mail do administrador', { required: true, type: 'email' })}
      </div>
      <div className="flex gap-2">
        <Button type="submit" disabled={create.isPending}>
          {create.isPending && <Loader2 className="animate-spin" />}
          Criar empresa
        </Button>
        <Button type="button" variant="ghost" onClick={onDone}>
          Cancelar
        </Button>
      </div>
    </form>
  )
}

function CompanyRow({ c }: { c: Company }) {
  const qc = useQueryClient()
  const [invite, setInvite] = useState<string | null>(null)
  const [panel, setPanel] = useState<'invite' | 'seats' | null>(null)
  const inviting = panel === 'invite'
  const togglePanel = (p: 'invite' | 'seats') => setPanel((cur) => (cur === p ? null : p))
  const [limit, setLimit] = useState(c.max_users === null ? '' : String(c.max_users))
  const saveSeats = useMutation({
    mutationFn: () =>
      api<Company>(`/platform/tenants/${c.id}`, {
        method: 'PATCH',
        json: { max_users: limit === '' ? null : Number(limit) },
      }),
    onSuccess: (r) => {
      qc.invalidateQueries({ queryKey: ['platform', 'tenants'] })
      setPanel(null)
      toast.success(`Licenças de ${r.name}: ${seatsLabel(r)}`)
    },
    onError: (e) => toast.error(e.message),
  })
  const over = c.max_users !== null && c.users_used > c.max_users
  const [email, setEmail] = useState('')
  const [name, setName] = useState('')
  const toggle = useMutation({
    mutationFn: () =>
      api<Company>(`/platform/tenants/${c.id}`, {
        method: 'PATCH',
        json: { status: c.status === 'active' ? 'suspended' : 'active' },
      }),
    onSuccess: (r) => {
      qc.invalidateQueries({ queryKey: ['platform', 'tenants'] })
      toast.success(r.status === 'active' ? `${r.name} reativada` : `${r.name} suspensa`)
    },
    onError: (e) => toast.error(e.message),
  })
  const adminInvite = useMutation({
    mutationFn: () =>
      api<{ invite_url: string }>(`/platform/tenants/${c.id}/admin-invite`, {
        method: 'POST',
        json: { email: email.trim(), name: name.trim() },
      }),
    onSuccess: (r) => {
      setInvite(r.invite_url)
      setPanel(null)
    },
    onError: (e) => toast.error(e.message),
  })

  return (
    <>
      <TableRow>
        <TableCell>
          <div className="font-medium">{c.name}</div>
          <a href={c.url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-xs text-primary hover:underline">
            {c.url.replace(/^https?:\/\//, '').replace(/\/$/, '')} <ExternalLink className="size-3" />
          </a>
        </TableCell>
        <TableCell className="font-mono text-xs">{c.ticket_prefix}</TableCell>
        <TableCell>
          <button
            type="button"
            onClick={() => togglePanel('seats')}
            className={over ? 'font-medium text-destructive hover:underline' : 'hover:underline'}
            title="Alterar licenças"
          >
            {seatsLabel(c)}
          </button>
          {over && <div className="text-xs text-destructive">acima do contratado</div>}
        </TableCell>
        <TableCell className="hidden lg:table-cell" title="Em aberto · abertos nos últimos 30 dias">
          {c.tickets_open} abertos
          <div className="text-xs text-muted-foreground">{c.tickets_30d} em 30 dias</div>
        </TableCell>
        <TableCell className="hidden md:table-cell">{c.entra_tenant_id ? 'Microsoft + senha' : 'Senha'}</TableCell>
        <TableCell>
          <Badge
            variant="outline"
            className={c.status === 'active' ? 'border-emerald-200 bg-emerald-50 text-emerald-700' : 'border-red-200 bg-red-50 text-red-700'}
          >
            {c.status === 'active' ? 'Ativa' : 'Suspensa'}
          </Badge>
        </TableCell>
        <TableCell className="hidden text-muted-foreground lg:table-cell">{formatDateTime(c.created_at)}</TableCell>
        <TableCell className="space-x-1 text-right whitespace-nowrap">
          <Button variant="ghost" size="sm" onClick={() => togglePanel('seats')}>
            Licenças
          </Button>
          <Button variant="ghost" size="sm" onClick={() => togglePanel('invite')}>
            Link de admin
          </Button>
          <Button
            variant="ghost"
            size="sm"
            className={c.status === 'active' ? 'text-destructive' : ''}
            disabled={toggle.isPending}
            onClick={() => {
              if (c.status === 'active' && !window.confirm(`Suspender ${c.name}? Os usuários perdem o acesso imediatamente.`)) return
              toggle.mutate()
            }}
          >
            {c.status === 'active' ? 'Suspender' : 'Reativar'}
          </Button>
        </TableCell>
      </TableRow>
      {panel === 'seats' && (
        <TableRow className="hover:bg-transparent">
          <TableCell colSpan={8} className="bg-muted/40">
            <form
              className="flex flex-wrap items-end gap-2"
              onSubmit={(e) => {
                e.preventDefault()
                saveSeats.mutate()
              }}
            >
              <div className="space-y-1">
                <Label htmlFor={`seats-${c.id}`}>Usuários contratados</Label>
                <Input
                  id={`seats-${c.id}`}
                  type="number"
                  min={0}
                  className="w-40"
                  placeholder="sem limite"
                  value={limit}
                  onChange={(e) => setLimit(e.target.value)}
                />
              </div>
              <Button type="submit" disabled={saveSeats.isPending}>
                Salvar
              </Button>
              <Button type="button" variant="ghost" onClick={() => setPanel(null)}>
                Cancelar
              </Button>
              <p className="w-full text-xs text-muted-foreground">
                Além de 1 administrador incluso. Em uso: {c.users_used} (ativos e convites pendentes). Reduzir abaixo do
                uso não desativa ninguém, só impede novos convites.
              </p>
            </form>
          </TableCell>
        </TableRow>
      )}
      {(inviting || invite) && (
        <TableRow className="hover:bg-transparent">
          <TableCell colSpan={8} className="bg-muted/40">
            {invite ? (
              <div className="space-y-2">
                <p className="text-sm">Envie este link ao administrador (válido por 72h):</p>
                <CopyLink url={invite} label={`Link de administrador de ${c.name}`} />
                <Button variant="ghost" size="sm" onClick={() => setInvite(null)}>
                  Fechar
                </Button>
              </div>
            ) : (
              <form
                className="grid gap-2 sm:grid-cols-[1fr_1fr_auto] sm:items-end"
                onSubmit={(e) => {
                  e.preventDefault()
                  adminInvite.mutate()
                }}
              >
                <div className="space-y-1">
                  <Label htmlFor={`an-${c.id}`}>Nome do administrador</Label>
                  <Input id={`an-${c.id}`} required value={name} onChange={(e) => setName(e.target.value)} />
                </div>
                <div className="space-y-1">
                  <Label htmlFor={`ae-${c.id}`}>E-mail</Label>
                  <Input id={`ae-${c.id}`} type="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
                </div>
                <Button type="submit" disabled={adminInvite.isPending}>
                  Gerar link
                </Button>
                <p className="text-xs text-muted-foreground sm:col-span-3">
                  Cria o administrador ou, se o e-mail já existir, gera um link para redefinir a senha dele.
                </p>
              </form>
            )}
          </TableCell>
        </TableRow>
      )}
    </>
  )
}

function Companies({ user, onLogout }: { user: PlatformUser; onLogout: () => void }) {
  const [creating, setCreating] = useState(false)
  const { data, isLoading } = useQuery({
    queryKey: ['platform', 'tenants'],
    queryFn: () => api<Company[]>('/platform/tenants'),
  })
  return (
    <div className="min-h-svh">
      <header className="flex h-16 items-center gap-3 border-b bg-sidebar px-4 text-sidebar-accent-foreground sm:px-6">
        <Logo />
        <span className="rounded bg-white/10 px-2 py-0.5 text-xs tracking-wide uppercase">Console</span>
        <div className="flex-1" />
        <span className="hidden text-sm sm:block">{user.name}</span>
        <Button variant="ghost" size="sm" className="text-sidebar-accent-foreground hover:bg-white/10" onClick={onLogout}>
          <LogOut /> Sair
        </Button>
      </header>
      <main className="mx-auto max-w-6xl space-y-5 px-4 py-6 sm:px-6">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <h1 className="text-2xl font-semibold tracking-tight">Empresas</h1>
            <p className="text-sm text-muted-foreground">
              Cada empresa tem endereço, usuários e dados próprios, isolados das demais.
            </p>
          </div>
          {!creating && (
            <Button onClick={() => setCreating(true)}>
              <Plus /> Nova empresa
            </Button>
          )}
        </div>
        {creating && (
          <Card>
            <CardHeader>
              <CardTitle className="text-base">Nova empresa</CardTitle>
              <CardDescription>Cria o espaço da empresa, as regras de SLA padrão e o convite do administrador.</CardDescription>
            </CardHeader>
            <CardContent>
              <CreateCompany onDone={() => setCreating(false)} />
            </CardContent>
          </Card>
        )}
        <div className="rounded-xl border bg-card shadow-xs">
          <Table>
            <TableHeader>
              <TableRow className="hover:bg-transparent">
                <TableHead>Empresa</TableHead>
                <TableHead>Prefixo</TableHead>
                <TableHead>Usuários</TableHead>
                <TableHead className="hidden lg:table-cell">Chamados</TableHead>
                <TableHead className="hidden md:table-cell">Login</TableHead>
                <TableHead>Situação</TableHead>
                <TableHead className="hidden lg:table-cell">Criada em</TableHead>
                <TableHead className="text-right">Ações</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {isLoading && (
                <TableRow>
                  <TableCell colSpan={8}>
                    <Skeleton className="h-5 w-full" />
                  </TableCell>
                </TableRow>
              )}
              {data?.length === 0 && (
                <TableRow className="hover:bg-transparent">
                  <TableCell colSpan={8} className="py-10 text-center text-muted-foreground">
                    <Building2 className="mx-auto mb-2 size-6" />
                    Nenhuma empresa cadastrada.
                  </TableCell>
                </TableRow>
              )}
              {data?.map((c) => <CompanyRow key={c.id} c={c} />)}
            </TableBody>
          </Table>
        </div>
      </main>
    </div>
  )
}
