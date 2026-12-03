import { Fragment, useEffect, useMemo, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { Inbox, Plus, Search, X } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Select, SelectContent, SelectItem, SelectSeparator, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Skeleton } from '@/components/ui/skeleton'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { useCurrentUser } from '@/lib/auth'
import { formatDateTime, formatRelative } from '@/lib/format'
import { isStaff } from '@/lib/types'
import { useStaffUsers, useTickets } from '../api'
import { SlaIndicator } from '../components/SlaIndicator'
import { PriorityLabel, StatusBadge } from '../components/badges'
import { DashboardCards } from '../components/DashboardCards'
import { Pagination } from '../components/Pagination'
import { CATEGORIES, CATEGORY_LABEL, PRIORITIES, PRIORITY_LABEL, STATUSES, STATUS_LABEL } from '../labels'
import type { Category, Priority, Status, TicketFilters } from '../types'

const ALL = '__all__'
const ACTIVE = 'active'
const ACTIVE_STATUSES: Status[] = ['open', 'in_progress', 'waiting_user']
const PAGE_SIZE = 20

export function TicketsListPage() {
  const user = useCurrentUser()
  const staff = isStaff(user)
  const navigate = useNavigate()
  const [params, setParams] = useSearchParams()
  const [search, setSearch] = useState(params.get('q') ?? '')

  const statusParam = params.get('status') ?? ''
  const filters: TicketFilters = useMemo(
    () => ({
      status: statusParam === ACTIVE ? ACTIVE_STATUSES : statusParam ? [statusParam as Status] : undefined,
      category: params.get('category') ? [params.get('category') as Category] : undefined,
      priority: params.get('priority') ? [params.get('priority') as Priority] : undefined,
      assignee: params.get('assignee') ?? undefined,
      q: params.get('q') ?? undefined,
      sla: (params.get('sla') as TicketFilters['sla']) ?? undefined,
      order: (params.get('order') as TicketFilters['order']) ?? undefined,
      page: Number(params.get('page') ?? 1),
      page_size: PAGE_SIZE,
    }),
    [params, statusParam],
  )

  const setParam = (key: string, value: string | undefined) => {
    setParams(
      (prev) => {
        const next = new URLSearchParams(prev)
        if (value) next.set(key, value)
        else next.delete(key)
        if (key !== 'page') next.delete('page')
        return next
      },
      { replace: true },
    )
  }

  // busca com debounce
  useEffect(() => {
    const t = setTimeout(() => {
      if ((params.get('q') ?? '') !== search.trim()) setParam('q', search.trim() || undefined)
    }, 300)
    return () => clearTimeout(t)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [search])

  const { data, isLoading, isError, error } = useTickets(filters)
  const { data: staffUsers } = useStaffUsers(staff)
  const hasFilters = ['status', 'category', 'priority', 'assignee', 'q', 'sla'].some((k) => params.get(k))

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">{staff ? 'Chamados' : 'Meus chamados'}</h1>
          <p className="text-sm text-muted-foreground">
            {staff ? 'Painel de atendimento da TI' : 'Acompanhe suas solicitações para a TI'}
          </p>
        </div>
        <Button asChild>
          <Link to="/tickets/novo">
            <Plus /> Novo chamado
          </Link>
        </Button>
      </div>

      {staff && (
        <DashboardCards
          active={statusParam && statusParam !== ACTIVE ? (statusParam as Status) : undefined}
          onSelect={(s) => setParam('status', s)}
          slaActive={params.get('sla') === 'breached'}
          onSlaSelect={(on) => setParam('sla', on ? 'breached' : undefined)}
        />
      )}

      <div className="flex flex-wrap items-center gap-2">
        <div className="relative w-full sm:w-80">
          <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Buscar por título, texto ou SON-0001"
            className="pl-9"
            aria-label="Buscar chamados"
          />
        </div>
        <FilterSelect
          label="Status"
          value={statusParam}
          onChange={(v) => setParam('status', v)}
          options={[[ACTIVE, 'Ativos (não resolvidos)'], ...STATUSES.map((s) => [s, STATUS_LABEL[s]] as [string, string])]}
          separatorAfter={0}
        />
        <FilterSelect
          label="Categoria"
          value={params.get('category') ?? ''}
          onChange={(v) => setParam('category', v)}
          options={CATEGORIES.map((c) => [c, CATEGORY_LABEL[c]])}
        />
        <FilterSelect
          label="Prioridade"
          value={params.get('priority') ?? ''}
          onChange={(v) => setParam('priority', v)}
          options={PRIORITIES.map((p) => [p, PRIORITY_LABEL[p]])}
        />
        {staff && (
          <FilterSelect
            label="Responsável"
            value={params.get('assignee') ?? ''}
            onChange={(v) => setParam('assignee', v)}
            options={[
              ['me', 'Atribuídos a mim'],
              ['none', 'Sem responsável'],
              ...(staffUsers ?? []).map((u) => [String(u.id), u.name] as [string, string]),
            ]}
            separatorAfter={1}
          />
        )}
        {staff && (
          <FilterSelect
            label="SLA"
            value={params.get('sla') ?? ''}
            onChange={(v) => setParam('sla', v)}
            options={[
              ['breached', 'Estourado'],
              ['due_soon', 'Vence em breve'],
            ]}
          />
        )}
        {staff && (
          <Select value={params.get('order') ?? 'updated'} onValueChange={(v) => setParam('order', v === 'updated' ? undefined : v)}>
            <SelectTrigger className="w-auto min-w-36" aria-label="Ordenar">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="updated">Ordenar: atualização</SelectItem>
              <SelectItem value="sla">Ordenar: prazo do SLA</SelectItem>
            </SelectContent>
          </Select>
        )}
        {hasFilters && (
          <Button
            variant="ghost"
            size="sm"
            onClick={() => {
              setSearch('')
              setParams({}, { replace: true })
            }}
          >
            <X /> Limpar
          </Button>
        )}
      </div>

      <div className="rounded-xl border bg-card shadow-xs">
        <Table>
          <TableHeader>
            <TableRow className="hover:bg-transparent">
              <TableHead className="w-24">Código</TableHead>
              <TableHead>Título</TableHead>
              <TableHead>Status</TableHead>
              <TableHead>Prioridade</TableHead>
              {staff && <TableHead>SLA</TableHead>}
              {staff && <TableHead>Solicitante</TableHead>}
              <TableHead>Responsável</TableHead>
              <TableHead className="text-right">Atualizado</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {isLoading &&
              Array.from({ length: 5 }).map((_, i) => (
                <TableRow key={i}>
                  <TableCell colSpan={staff ? 8 : 6}>
                    <Skeleton className="h-5 w-full" />
                  </TableCell>
                </TableRow>
              ))}
            {data?.items.map((t) => (
              <TableRow key={t.id} className="cursor-pointer" onClick={() => navigate(`/tickets/${t.id}`)}>
                <TableCell className="font-mono text-xs text-muted-foreground">{t.code}</TableCell>
                <TableCell className="max-w-md whitespace-normal">
                  <Link to={`/tickets/${t.id}`} className="font-medium hover:underline" onClick={(e) => e.stopPropagation()}>
                    {t.title}
                  </Link>
                  <div className="text-xs text-muted-foreground">{CATEGORY_LABEL[t.category]}</div>
                </TableCell>
                <TableCell>
                  <StatusBadge status={t.status} />
                </TableCell>
                <TableCell>
                  <PriorityLabel priority={t.priority} />
                </TableCell>
                {staff && (
                  <TableCell>
                    <SlaIndicator sla={t.sla} status={t.status} />
                  </TableCell>
                )}
                {staff && <TableCell>{t.requester.name}</TableCell>}
                <TableCell className={t.assignee ? '' : 'text-muted-foreground'}>{t.assignee?.name ?? '—'}</TableCell>
                <TableCell className="text-right text-muted-foreground" title={formatDateTime(t.updated_at)}>
                  {formatRelative(t.updated_at)}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
        {isError && <p className="p-6 text-center text-sm text-destructive">{(error as Error).message}</p>}
        {data && data.items.length === 0 && (
          <div className="flex flex-col items-center gap-2 px-6 py-12 text-center">
            <Inbox className="size-8 text-muted-foreground" />
            <p className="font-medium">{hasFilters ? 'Nenhum chamado encontrado' : 'Nenhum chamado ainda'}</p>
            <p className="text-sm text-muted-foreground">
              {hasFilters ? 'Ajuste os filtros ou a busca.' : 'Quando você abrir um chamado, ele aparece aqui.'}
            </p>
          </div>
        )}
      </div>

      {data && data.total > 0 && (
        <Pagination page={data.page} pageSize={data.page_size} total={data.total} onPage={(p) => setParam('page', String(p))} />
      )}
    </div>
  )
}

function FilterSelect({
  label,
  value,
  onChange,
  options,
  separatorAfter,
}: {
  label: string
  value: string
  onChange: (v: string | undefined) => void
  options: [string, string][]
  separatorAfter?: number
}) {
  return (
    <Select value={value || ALL} onValueChange={(v) => onChange(v === ALL ? undefined : v)}>
      <SelectTrigger className="w-auto min-w-36" aria-label={label}>
        <SelectValue />
      </SelectTrigger>
      <SelectContent>
        <SelectItem value={ALL}>{label}: todos</SelectItem>
        <SelectSeparator />
        {options.map(([v, l], i) => (
          <Fragment key={v}>
            <SelectItem value={v}>{l}</SelectItem>
            {separatorAfter === i && <SelectSeparator />}
          </Fragment>
        ))}
      </SelectContent>
    </Select>
  )
}
