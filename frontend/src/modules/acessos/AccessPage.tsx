import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { AlertTriangle, CalendarClock, DoorOpen, FlaskConical, KeyRound, Search, ShieldCheck, X } from 'lucide-react'
import { StatCard } from '@/components/StatCard'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Skeleton } from '@/components/ui/skeleton'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { useCurrentUser } from '@/lib/auth'
import { formatDateTime } from '@/lib/format'
import { isStaff } from '@/lib/types'
import { cn } from '@/lib/utils'
import { useAccessSummary, useGrants, useMyAccess } from './api'
import { GrantActions } from './GrantActions'
import { GrantForm } from './GrantForm'
import { KIND_ICON, KIND_LABEL, STATUS_LABEL } from './labels'
import { ResourcesPanel } from './ResourcesPanel'
import type { Grant, GrantFilters, GrantStatus } from './types'

const VIEWS: { key: string; label: string; filters: GrantFilters }[] = [
  { key: 'active', label: 'Ativos', filters: { status: ['active'] } },
  { key: 'attention', label: 'Precisam de atenção', filters: { attention: true } },
  { key: 'revoked', label: 'Revogados', filters: { status: ['revoked'] } },
  { key: 'all', label: 'Todos', filters: {} },
]

export function AccessPage() {
  const user = useCurrentUser()
  return isStaff(user) ? <StaffAccessPage admin={user.role === 'admin'} /> : <MyAccessPage />
}

function StaffAccessPage({ admin }: { admin: boolean }) {
  const [params, setParams] = useSearchParams()
  const tab = params.get('aba') === 'recursos' ? 'recursos' : 'concessoes'
  const view = VIEWS.find((v) => v.key === params.get('ver')) ?? VIEWS[0]
  const [search, setSearch] = useState(params.get('q') ?? '')
  const { data: summary } = useAccessSummary()
  const q = params.get('q') ?? undefined
  const { data: grants, isLoading } = useGrants({ ...view.filters, q }, tab === 'concessoes')

  const set = (key: string, value?: string) => {
    const next = new URLSearchParams(params)
    if (value) next.set(key, value)
    else next.delete(key)
    setParams(next, { replace: true })
  }
  useEffect(() => {
    const id = setTimeout(() => {
      if ((params.get('q') ?? '') !== search.trim()) set('q', search.trim() || undefined)
    }, 300)
    return () => clearTimeout(id)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [search])

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Acessos</h1>
        <p className="text-sm text-muted-foreground">Portas (Control iD), grupos e licenças do Microsoft 365.</p>
      </div>

      {summary?.integration === 'simulated' && (
        <div className="flex items-start gap-2 rounded-lg border border-sky-200 bg-sky-50 p-3 text-sm text-sky-900">
          <FlaskConical className="mt-0.5 size-4 shrink-0" />
          <span>
            <strong>Modo simulado.</strong> As concessões são registradas, mas nada é enviado aos equipamentos nem ao
            Microsoft 365. A Sonand ativa a integração real quando o ambiente estiver pronto.
          </span>
        </div>
      )}
      {summary?.integration === 'live' && !summary.microsoft_linked && (
        <div className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900">
          <AlertTriangle className="mt-0.5 size-4 shrink-0" />
          Empresa sem diretório Microsoft vinculado: grupos e licenças vão falhar até a Sonand configurar o vínculo.
        </div>
      )}

      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        <StatCard label="Portas liberadas" value={summary?.doors} icon={DoorOpen} />
        <StatCard label="Grupos e licenças" value={summary?.systems} icon={ShieldCheck} tone="text-sky-700 bg-sky-50" />
        <StatCard
          label="Vencem em 7 dias"
          value={summary?.expiring_7d}
          icon={CalendarClock}
          tone="text-amber-700 bg-amber-50"
        />
        <StatCard
          label="Precisam de atenção"
          value={summary?.attention}
          icon={AlertTriangle}
          tone="text-red-700 bg-red-50"
          alert={(summary?.attention ?? 0) > 0}
          active={tab === 'concessoes' && view.key === 'attention'}
          onClick={() => {
            const next = new URLSearchParams(params)
            next.delete('aba')
            next.set('ver', 'attention')
            setParams(next, { replace: true })
          }}
        />
      </div>

      <div className="flex gap-1 border-b" role="tablist">
        {[
          ['concessoes', 'Concessões'],
          ['recursos', 'Recursos'],
        ].map(([key, label]) => (
          <button
            key={key}
            role="tab"
            aria-selected={tab === key}
            onClick={() => set('aba', key === 'recursos' ? 'recursos' : undefined)}
            className={cn(
              '-mb-px border-b-2 px-4 py-2 text-sm font-medium',
              tab === key ? 'border-primary text-foreground' : 'border-transparent text-muted-foreground hover:text-foreground',
            )}
          >
            {label}
          </button>
        ))}
      </div>

      {tab === 'recursos' ? (
        <ResourcesPanel admin={admin} />
      ) : (
        <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_20rem]">
          <div className="min-w-0 space-y-3">
            <div className="flex flex-wrap items-center gap-2">
              <div className="relative min-w-52 flex-1">
                <Search className="absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
                <Input
                  className="pl-9"
                  placeholder="Buscar pessoa ou recurso"
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  aria-label="Buscar acessos"
                />
              </div>
              <div className="flex flex-wrap gap-1 rounded-lg bg-muted p-1">
                {VIEWS.map((v) => (
                  <button
                    key={v.key}
                    type="button"
                    aria-pressed={view.key === v.key}
                    onClick={() => set('ver', v.key === 'active' ? undefined : v.key)}
                    className={cn(
                      'rounded-md px-3 py-1 text-sm font-medium',
                      view.key === v.key ? 'bg-card shadow-xs' : 'text-muted-foreground',
                    )}
                  >
                    {v.label}
                  </button>
                ))}
              </div>
              {q && (
                <Button variant="ghost" size="sm" onClick={() => setSearch('')}>
                  <X /> Limpar
                </Button>
              )}
            </div>
            <div className="overflow-hidden rounded-xl border bg-card">
              {isLoading ? (
                <div className="space-y-2 p-4">
                  {Array.from({ length: 4 }, (_, i) => (
                    <Skeleton key={i} className="h-10" />
                  ))}
                </div>
              ) : !grants?.length ? (
                <div className="flex flex-col items-center gap-2 py-14 text-center">
                  <KeyRound className="size-8 text-muted-foreground" />
                  <p className="text-sm text-muted-foreground">Nenhum acesso nesta lista.</p>
                </div>
              ) : (
                <GrantsTable grants={grants} />
              )}
            </div>
          </div>
          <Card className="h-fit gap-3">
            <CardHeader>
              <CardTitle className="text-sm">Conceder acesso</CardTitle>
            </CardHeader>
            <CardContent>
              <GrantForm />
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  )
}

export function StatusBadge({ status, error }: { status: GrantStatus; error?: string | null }) {
  const s = STATUS_LABEL[status]
  return (
    <span className="inline-flex flex-col gap-0.5">
      <Badge variant="outline" className={s.className}>
        {s.label}
      </Badge>
      {error && <span className="max-w-56 text-xs text-red-700">{error}</span>}
    </span>
  )
}

function GrantsTable({ grants }: { grants: Grant[] }) {
  return (
    <Table>
      <TableHeader>
        <TableRow>
          <TableHead>Pessoa</TableHead>
          <TableHead>Recurso</TableHead>
          <TableHead>Situação</TableHead>
          <TableHead>Validade</TableHead>
          <TableHead>Concedido</TableHead>
          <TableHead />
        </TableRow>
      </TableHeader>
      <TableBody>
        {grants.map((g) => {
          const Icon = KIND_ICON[g.resource.kind]
          return (
            <TableRow key={g.id}>
              <TableCell>
                <div className="font-medium">{g.user.name}</div>
                <div className="text-xs text-muted-foreground">{g.user.email}</div>
              </TableCell>
              <TableCell>
                <div className="flex items-center gap-1.5" title={KIND_LABEL[g.resource.kind]}>
                  <Icon className="size-4 shrink-0 text-primary" /> {g.resource.name}
                </div>
                {g.ticket && (
                  <Link to={`/tickets/${g.ticket.id}`} className="text-xs text-primary hover:underline">
                    {g.ticket.code}
                  </Link>
                )}
              </TableCell>
              <TableCell>
                <StatusBadge status={g.status} error={g.last_error} />
                {g.status === 'revoked' && (
                  <div className="text-xs text-muted-foreground">
                    {formatDateTime(g.revoked_at)} · {g.revoke_reason}
                  </div>
                )}
              </TableCell>
              <TableCell className="whitespace-nowrap text-sm">
                {g.expires_at ? formatDateTime(g.expires_at) : <span className="text-muted-foreground">Sem prazo</span>}
              </TableCell>
              <TableCell className="text-sm whitespace-nowrap">
                <div>{formatDateTime(g.granted_at ?? g.created_at)}</div>
                <div className="text-xs text-muted-foreground">por {g.granted_by.name}</div>
              </TableCell>
              <TableCell className="text-right">
                <GrantActions grant={g} />
              </TableCell>
            </TableRow>
          )
        })}
      </TableBody>
    </Table>
  )
}

function MyAccessPage() {
  const { data: grants, isLoading } = useMyAccess()
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Meus acessos</h1>
        <p className="text-sm text-muted-foreground">
          Portas, sistemas e licenças liberados para você. Precisa de outro?{' '}
          <Link to="/tickets/novo" className="text-primary hover:underline">
            Abra um chamado
          </Link>
          .
        </p>
      </div>
      {isLoading ? (
        <Skeleton className="h-32" />
      ) : !grants?.length ? (
        <p className="rounded-xl border bg-card py-12 text-center text-sm text-muted-foreground">Nenhum acesso liberado ainda.</p>
      ) : (
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
          {grants.map((g) => {
            const Icon = KIND_ICON[g.resource.kind]
            return (
              <div key={g.id} className="flex items-start gap-3 rounded-xl border bg-card p-4">
                <span className="flex size-10 shrink-0 items-center justify-center rounded-lg bg-accent text-primary">
                  <Icon className="size-5" />
                </span>
                <div>
                  <div className="font-medium">{g.resource.name}</div>
                  <div className="text-xs text-muted-foreground">{KIND_LABEL[g.resource.kind]}</div>
                  <div className="mt-1 text-xs text-muted-foreground">
                    {g.expires_at ? `Válido até ${formatDateTime(g.expires_at)}` : `Desde ${formatDateTime(g.granted_at)}`}
                  </div>
                </div>
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}
