import type { ReactNode } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { ChevronRight, Inbox } from 'lucide-react'
import { Skeleton } from '@/components/ui/skeleton'
import { formatRelative } from '@/lib/format'
import { cn } from '@/lib/utils'
import { useAccessSummary, useMyAccess } from '@/modules/acessos/api'
import { KIND_ICON } from '@/modules/acessos/labels'
import { usePayablesSummary } from '@/modules/contas/api'
import { formatBRL } from '@/modules/contas/format'
import { useInventorySummary, useItems } from '@/modules/estoque/api'
import { useTickets } from '@/modules/tickets/api'
import { DashboardCards } from '@/modules/tickets/components/DashboardCards'
import { SlaIndicator } from '@/modules/tickets/components/SlaIndicator'
import { StatusBadge } from '@/modules/tickets/components/badges'
import { CATEGORY_LABEL, PRIORITY_LABEL } from '@/modules/tickets/labels'
import type { Category, Priority, TicketSummary } from '@/modules/tickets/types'
import { useTicketStats } from '../api'
import type { Period } from '../types'
import { BarList, TrendChart } from './charts'

// ---------------------------------------------------------------- peças comuns

const plural = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`

function Empty({ children }: { children: ReactNode }) {
  return (
    <div className="flex flex-col items-center gap-2 py-6 text-center text-sm text-muted-foreground">
      <Inbox className="size-6 opacity-60" aria-hidden />
      {children}
    </div>
  )
}

function Loading({ rows = 3 }: { rows?: number }) {
  return (
    <div className="space-y-2.5">
      {Array.from({ length: rows }).map((_, i) => (
        <Skeleton key={i} className="h-8 w-full" />
      ))}
    </div>
  )
}

/** Número grande com rótulo; vira link quando recebe `to`. */
function Metric({ label, value, hint, to, tone }: { label: string; value: ReactNode; hint?: ReactNode; to?: string; tone?: 'alert' | 'warn' }) {
  const body = (
    <>
      <span className="block text-xs text-muted-foreground">{label}</span>
      <span
        className={cn(
          'block font-display text-2xl font-semibold tabular-nums text-heading',
          tone === 'alert' && 'text-red-700',
          tone === 'warn' && 'text-amber-700',
        )}
      >
        {value}
      </span>
      {hint && <span className="block text-xs text-muted-foreground">{hint}</span>}
    </>
  )
  const cls = 'block rounded-xl border bg-background/60 p-3.5 transition-all duration-200'
  return to ? (
    <Link to={to} className={cn(cls, 'hover:-translate-y-0.5 hover:border-primary/40 hover:shadow-sm')}>
      {body}
    </Link>
  ) : (
    <div className={cls}>{body}</div>
  )
}

function TicketRows({ items, empty }: { items?: TicketSummary[]; empty: string }) {
  if (!items) return <Loading />
  if (!items.length) return <Empty>{empty}</Empty>
  return (
    <ul className="-mx-2">
      {items.map((t, i) => (
        <li key={t.id} className="animate-rise" style={{ animationDelay: `${i * 40}ms` }}>
          <Link to={`/tickets/${t.id}`} className="group flex items-center gap-3 rounded-lg px-2 py-2.5 transition-colors hover:bg-accent/50">
            <span className="w-20 shrink-0 font-mono text-xs text-muted-foreground">{t.code}</span>
            <span className="min-w-0 flex-1">
              <span className="block truncate text-sm font-medium">{t.title}</span>
              <span className="block text-xs text-muted-foreground">{formatRelative(t.updated_at)}</span>
            </span>
            <StatusBadge status={t.status} className="hidden @sm:inline-flex" />
            <ChevronRight className="size-4 shrink-0 text-muted-foreground transition-transform group-hover:translate-x-0.5" />
          </Link>
        </li>
      ))}
    </ul>
  )
}

// ---------------------------------------------------------------- chamados

export function TicketsOverviewWidget() {
  const navigate = useNavigate()
  return (
    <DashboardCards
      onSelect={(s) => navigate(s ? `/tickets?status=${s}` : '/tickets')}
      slaActive={false}
      onSlaSelect={() => navigate('/tickets?sla=breached&order=sla')}
    />
  )
}

export function TicketsSlaWidget() {
  const { data } = useTickets({ sla: 'breached', order: 'sla', page_size: 5 })
  return (
    <div className="space-y-2">
      <TicketRows items={data?.items} empty="Nenhum chamado com SLA estourado." />
      {data && data.total > 5 && (
        <Link to="/tickets?sla=breached&order=sla" className="block text-right text-xs font-medium text-primary hover:underline">
          Ver todos os {data.total}
        </Link>
      )}
    </div>
  )
}

export function TicketsTrendWidget({ period, table }: { period: Period; table: boolean }) {
  const { data } = useTicketStats(period)
  if (!data) return <Skeleton className="h-56 w-full" />
  return (
    <div className="space-y-3">
      <div className="flex gap-6 text-sm">
        <span>
          <span className="font-display text-xl font-semibold text-heading tabular-nums">{data.opened}</span>{' '}
          <span className="text-muted-foreground">abertos</span>
        </span>
        <span>
          <span className="font-display text-xl font-semibold text-heading tabular-nums">{data.resolved}</span>{' '}
          <span className="text-muted-foreground">resolvidos</span>
        </span>
      </div>
      <TrendChart data={data.trend} table={table} />
    </div>
  )
}

export function TicketsByCategoryWidget({ period }: { period: Period }) {
  const { data } = useTicketStats(period)
  const navigate = useNavigate()
  if (!data) return <Loading rows={5} />
  if (!data.opened) return <Empty>Nenhum chamado aberto no período.</Empty>
  const rows = (Object.keys(CATEGORY_LABEL) as Category[])
    .map((c) => ({ key: c, label: CATEGORY_LABEL[c], value: data.by_category[c] ?? 0 }))
    .sort((a, b) => b.value - a.value)
  return <BarList rows={rows} onPick={(c) => navigate(`/tickets?category=${c}`)} />
}

export function TicketsByPriorityWidget({ period }: { period: Period }) {
  const { data } = useTicketStats(period)
  const navigate = useNavigate()
  if (!data) return <Loading rows={3} />
  if (!data.opened) return <Empty>Nenhum chamado aberto no período.</Empty>
  const rows = (['high', 'medium', 'low'] as Priority[]).map((p) => ({ key: p, label: PRIORITY_LABEL[p], value: data.by_priority[p] ?? 0 }))
  return <BarList rows={rows} onPick={(p) => navigate(`/tickets?priority=${p}`)} />
}

export function RecentTicketsWidget() {
  const { data } = useTickets({ page_size: 6 })
  return <TicketRows items={data?.items} empty="Nenhum chamado ainda." />
}

export function MyQueueWidget() {
  const { data } = useTickets({ assignee: 'me', status: ['open', 'in_progress', 'waiting_user'], order: 'sla', page_size: 6 })
  if (!data) return <Loading />
  if (!data.items.length) return <Empty>Nada na sua fila agora.</Empty>
  return (
    <ul className="-mx-2">
      {data.items.map((t, i) => (
        <li key={t.id} className="animate-rise" style={{ animationDelay: `${i * 40}ms` }}>
          <Link to={`/tickets/${t.id}`} className="group flex items-center gap-3 rounded-lg px-2 py-2.5 transition-colors hover:bg-accent/50">
            <span className="min-w-0 flex-1">
              <span className="block truncate text-sm font-medium">{t.title}</span>
              <span className="block font-mono text-xs text-muted-foreground">{t.code}</span>
            </span>
            <span className="hidden text-xs @sm:block">
              <SlaIndicator sla={t.sla} status={t.status} />
            </span>
            <ChevronRight className="size-4 shrink-0 text-muted-foreground transition-transform group-hover:translate-x-0.5" />
          </Link>
        </li>
      ))}
    </ul>
  )
}

// ---------------------------------------------------------------- outros módulos

export function InventoryWidget() {
  const { data } = useInventorySummary()
  const { data: low } = useItems({ low_stock: true })
  if (!data) return <Loading />
  return (
    <div className="space-y-3">
      <div className="grid grid-cols-2 gap-2.5">
        <Metric label="Abaixo do mínimo" value={data.low_stock} tone={data.low_stock ? 'alert' : undefined} to="/estoque?low=1" />
        <Metric label="Saídas (30 dias)" value={data.exits_30d} hint={plural(data.items, 'item cadastrado', 'itens cadastrados')} to="/estoque" />
      </div>
      {!!low?.length && (
        <ul className="space-y-1 text-sm">
          {low.slice(0, 4).map((i) => (
            <li key={i.id}>
              <Link to={`/estoque/${i.id}`} className="flex justify-between gap-2 rounded-md px-1 py-1 hover:bg-accent/50">
                <span className="truncate">{i.name}</span>
                <span className="shrink-0 text-xs text-red-700 tabular-nums">
                  {i.quantity}/{i.min_quantity} {i.unit}
                </span>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

export function PayablesWidget() {
  const { data } = usePayablesSummary()
  if (!data) return <Loading />
  return (
    <div className="grid grid-cols-2 gap-2.5">
      <Metric label="Vencidas" value={formatBRL(data.overdue.total)} hint={plural(data.overdue.count, 'conta', 'contas')} tone={data.overdue.count ? 'alert' : undefined} to="/contas" />
      <Metric label="Vencem em 7 dias" value={formatBRL(data.due_7d.total)} hint={plural(data.due_7d.count, 'conta', 'contas')} tone={data.due_7d.count ? 'warn' : undefined} to="/contas" />
      <Metric label="A conferir" value={data.to_review} to="/contas" />
      <Metric label="Pagas no mês" value={formatBRL(data.paid_month.total)} hint={plural(data.paid_month.count, 'conta', 'contas')} />
    </div>
  )
}

export function AccessWidget() {
  const { data } = useAccessSummary()
  if (!data) return <Loading />
  return (
    <div className="grid grid-cols-2 gap-2.5">
      <Metric label="Acessos ativos" value={data.active} hint={`${plural(data.doors, 'porta', 'portas')} · ${plural(data.systems, 'sistema', 'sistemas')}`} to="/acessos" />
      <Metric label="Precisam de atenção" value={data.attention} tone={data.attention ? 'alert' : undefined} to="/acessos" />
      <Metric label="Vencem em 7 dias" value={data.expiring_7d} tone={data.expiring_7d ? 'warn' : undefined} to="/acessos" />
    </div>
  )
}

export function MyAccessWidget() {
  const { data } = useMyAccess()
  if (!data) return <Loading />
  const active = data.filter((g) => g.status === 'active')
  if (!active.length) return <Empty>Você ainda não tem acessos liberados pela TI.</Empty>
  return (
    <ul className="space-y-1.5">
      {active.slice(0, 6).map((g) => {
        const Icon = KIND_ICON[g.resource.kind]
        return (
          <li key={g.id} className="flex items-center gap-3 rounded-lg px-1 py-1.5 text-sm">
            <span className="flex size-8 shrink-0 items-center justify-center rounded-lg bg-accent text-accent-foreground">
              <Icon className="size-4" />
            </span>
            <span className="min-w-0 flex-1 truncate">{g.resource.name}</span>
            {g.expires_at && <span className="shrink-0 text-xs text-muted-foreground">até {new Date(g.expires_at).toLocaleDateString('pt-BR')}</span>}
          </li>
        )
      })}
    </ul>
  )
}
