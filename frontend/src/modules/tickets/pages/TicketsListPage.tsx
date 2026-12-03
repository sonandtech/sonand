import { Fragment, useEffect, useMemo, useState } from 'react'
import { Link, useLocation, useNavigate, useSearchParams } from 'react-router-dom'
import { CalendarDays, Inbox, Mail, Plus, Search, X } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover'
import { Select, SelectContent, SelectItem, SelectSeparator, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Skeleton } from '@/components/ui/skeleton'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { useCurrentUser } from '@/lib/auth'
import { cn } from '@/lib/utils'
import { formatDateTime, formatRelative } from '@/lib/format'
import { isStaff } from '@/lib/types'
import { useDepartments } from '@/modules/setores/api'
import { useStaffUsers, useTickets } from '../api'
import { SlaIndicator } from '../components/SlaIndicator'
import { PriorityLabel, StatusBadge } from '../components/badges'
import { Pagination } from '../components/Pagination'
import { DATE_PRESETS, presetRange, rangeLabel, STATUS_TABS, statusesFor } from '../filters'
import { CATEGORIES, CATEGORY_LABEL, PRIORITIES, PRIORITY_LABEL } from '../labels'
import type { Category, Priority, TicketFilters } from '../types'

const ALL = '__all__'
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
      status: statusesFor(statusParam),
      category: params.get('category') ? [params.get('category') as Category] : undefined,
      priority: params.get('priority') ? [params.get('priority') as Priority] : undefined,
      department: params.get('setor') ? [Number(params.get('setor'))] : undefined,
      assignee: params.get('assignee') ?? undefined,
      q: params.get('q') ?? undefined,
      sla: (params.get('sla') as TicketFilters['sla']) ?? undefined,
      order: (params.get('order') as TicketFilters['order']) ?? undefined,
      created_from: params.get('de') ?? undefined,
      created_to: params.get('ate') ?? undefined,
      page: Number(params.get('page') ?? 1),
      page_size: PAGE_SIZE,
    }),
    [params, statusParam],
  )

  const setParam = (key: string, value: string | undefined) => setMany({ [key]: value })
  const setMany = (values: Record<string, string | undefined>) => {
    setParams(
      (prev) => {
        const next = new URLSearchParams(prev)
        for (const [key, value] of Object.entries(values)) {
          if (value) next.set(key, value)
          else next.delete(key)
        }
        if (!('page' in values)) next.delete('page')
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
  const { data: departments } = useDepartments()
  const multiDept = (departments?.length ?? 0) > 1
  const hasFilters = ['status', 'setor', 'category', 'priority', 'assignee', 'q', 'sla', 'de', 'ate'].some((k) => params.get(k))

  // "Por data" no menu lateral abre o seletor de período
  const location = useLocation()
  const wantsDate = (location.state as { openDate?: boolean } | null)?.openDate
  const [dateOpen, setDateOpen] = useState(false)
  const [seenKey, setSeenKey] = useState<string | null>(wantsDate ? null : location.key)
  if (location.key !== seenKey) {
    setSeenKey(location.key)
    if (wantsDate) setDateOpen(true)
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-3xl font-semibold">{staff ? 'Chamados' : 'Meus chamados'}</h1>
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


      <div className="flex flex-wrap items-center gap-2" role="tablist" aria-label="Status">
        {STATUS_TABS.map((t) => {
          const on = statusParam === t.key
          return (
            <button
              key={t.key}
              type="button"
              role="tab"
              aria-selected={on}
              onClick={() => setParam('status', t.key || undefined)}
              className={cn(
                'h-9 rounded-full border px-4 text-sm font-medium transition-all duration-200 active:scale-95',
                on
                  ? 'border-primary bg-primary text-primary-foreground shadow-sm shadow-primary/20'
                  : 'bg-card text-foreground hover:border-primary/40 hover:text-primary',
              )}
            >
              {t.label}
            </button>
          )
        })}
        <DateFilter
          from={params.get('de')}
          to={params.get('ate')}
          open={dateOpen}
          onOpenChange={setDateOpen}
          onChange={(from, to) => setMany({ de: from, ate: to })}
        />
      </div>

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
        {multiDept && (
          <FilterSelect
            label="Setor"
            value={params.get('setor') ?? ''}
            onChange={(v) => setParam('setor', v)}
            options={departments!.map((d) => [String(d.id), d.name] as [string, string])}
          />
        )}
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

      <div className="overflow-hidden rounded-2xl border bg-card shadow-xs">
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
              <TableRow key={t.id} className="cursor-pointer transition-colors hover:bg-accent/40" onClick={() => navigate(`/tickets/${t.id}`)}>
                <TableCell className="font-mono text-xs text-muted-foreground">{t.code}</TableCell>
                <TableCell className="max-w-md whitespace-normal">
                  <Link to={`/tickets/${t.id}`} className="font-medium hover:underline" onClick={(e) => e.stopPropagation()}>
                    {t.title}
                  </Link>
                  {t.source === 'email' && (
                    <Mail className="ml-1.5 inline size-3.5 align-[-2px] text-muted-foreground" aria-label="aberto por e-mail" />
                  )}
                  <div className="text-xs text-muted-foreground">
                    {CATEGORY_LABEL[t.category]}
                    {multiDept && ` · ${t.department.name}`}
                  </div>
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

function DateFilter({
  from,
  to,
  open,
  onOpenChange,
  onChange,
}: {
  from: string | null
  to: string | null
  open: boolean
  onOpenChange: (open: boolean) => void
  onChange: (from: string | undefined, to: string | undefined) => void
}) {
  const label = rangeLabel(from, to)
  return (
    <Popover open={open} onOpenChange={onOpenChange}>
      <PopoverTrigger asChild>
        <button
          type="button"
          className={cn(
            'group inline-flex h-9 items-center gap-2 rounded-full border px-4 text-sm font-medium transition-all duration-200 active:scale-95',
            label ? 'border-primary bg-accent text-accent-foreground' : 'bg-card hover:border-primary/40 hover:text-primary',
          )}
        >
          <CalendarDays className="size-4 group-hover:animate-pop" />
          {label ?? 'Data'}
        </button>
      </PopoverTrigger>
      <PopoverContent className="w-80 space-y-4">
        <div>
          <p className="font-medium text-heading">Data de abertura</p>
          <p className="text-xs text-muted-foreground">Mostra os chamados abertos no período.</p>
        </div>
        <div className="grid grid-cols-2 gap-2">
          {DATE_PRESETS.map((p) => {
            const r = presetRange(p.key)
            const on = from === r.from && to === r.to
            return (
              <button
                key={p.key}
                type="button"
                onClick={() => onChange(r.from, r.to)}
                className={cn(
                  'h-9 rounded-lg border text-sm transition-colors',
                  on ? 'border-primary bg-primary text-primary-foreground' : 'hover:border-primary/40 hover:bg-accent',
                )}
              >
                {p.label}
              </button>
            )
          })}
        </div>
        <div className="grid grid-cols-2 gap-3">
          <div className="space-y-1.5">
            <Label htmlFor="date-from">De</Label>
            <Input id="date-from" type="date" value={from ?? ''} max={to ?? undefined} onChange={(e) => onChange(e.target.value || undefined, to ?? undefined)} />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="date-to">Até</Label>
            <Input id="date-to" type="date" value={to ?? ''} min={from ?? undefined} onChange={(e) => onChange(from ?? undefined, e.target.value || undefined)} />
          </div>
        </div>
        <div className="flex justify-between">
          <Button variant="ghost" size="sm" disabled={!label} onClick={() => onChange(undefined, undefined)}>
            Limpar data
          </Button>
          <Button size="sm" onClick={() => onOpenChange(false)}>
            Pronto
          </Button>
        </div>
      </PopoverContent>
    </Popover>
  )
}
