import { useMemo, useState, type ReactNode } from 'react'
import { Info } from 'lucide-react'
import { Card, CardContent } from '@/components/ui/card'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Skeleton } from '@/components/ui/skeleton'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { useCurrentUser } from '@/lib/auth'
import { formatMinutes } from '@/lib/format'
import { cn } from '@/lib/utils'
import { useMetrics } from '../api'
import { Avatar } from '../components/Conversation'
import type { OperatorMetrics } from '../types'

const TZ = 'America/Sao_Paulo'
const isoDay = (d: Date) => new Intl.DateTimeFormat('en-CA', { timeZone: TZ }).format(d) // AAAA-MM-DD

const PERIODS = {
  '7': 'Últimos 7 dias',
  '30': 'Últimos 30 dias',
  '90': 'Últimos 90 dias',
  month: 'Este mês',
} as const
type Period = keyof typeof PERIODS

function range(period: Period): [string, string] {
  const today = new Date()
  const to = isoDay(today)
  if (period === 'month') return [`${to.slice(0, 8)}01`, to]
  const from = new Date(today.getTime() - (Number(period) - 1) * 86_400_000)
  return [isoDay(from), to]
}

function Pct({ value }: { value: number | null }) {
  if (value === null) return <span className="text-muted-foreground">—</span>
  const tone = value >= 90 ? 'bg-emerald-600' : value >= 70 ? 'bg-amber-500' : 'bg-red-600'
  return (
    <span className="inline-flex items-center gap-2">
      <span className="h-1.5 w-14 overflow-hidden rounded-full bg-muted" aria-hidden>
        <span className={cn('block h-full rounded-full', tone)} style={{ width: `${Math.min(100, value)}%` }} />
      </span>
      <span className="tabular-nums">{value.toLocaleString('pt-BR', { maximumFractionDigits: 1 })}%</span>
    </span>
  )
}

function Kpi({ label, value, hint }: { label: string; value: ReactNode; hint?: string }) {
  return (
    <Card className="gap-1 py-4">
      <CardContent className="space-y-1">
        <div className="text-sm text-muted-foreground">{label}</div>
        <div className="text-2xl font-semibold tabular-nums">{value}</div>
        {hint && <div className="text-xs text-muted-foreground">{hint}</div>}
      </CardContent>
    </Card>
  )
}

function Row({ m, highlight }: { m: OperatorMetrics; highlight?: boolean }) {
  return (
    <TableRow className={highlight ? 'bg-muted/50 font-medium hover:bg-muted/50' : undefined}>
      <TableCell>
        {m.user ? (
          <span className="flex items-center gap-2.5">
            <Avatar name={m.user.name} />
            {m.user.name}
          </span>
        ) : (
          'Equipe (total)'
        )}
      </TableCell>
      <TableCell className="text-right tabular-nums">{m.first_responses}</TableCell>
      <TableCell className="text-right tabular-nums">{formatMinutes(m.avg_first_response_minutes)}</TableCell>
      <TableCell>
        <Pct value={m.first_response_sla_pct} />
      </TableCell>
      <TableCell className="text-right tabular-nums">{m.resolved}</TableCell>
      <TableCell className="text-right tabular-nums">{formatMinutes(m.avg_resolution_minutes)}</TableCell>
      <TableCell>
        <Pct value={m.resolution_sla_pct} />
      </TableCell>
      <TableCell className="text-right tabular-nums">{m.reopened}</TableCell>
      <TableCell className="text-right tabular-nums">{m.open_assigned}</TableCell>
      <TableCell className={cn('text-right tabular-nums', m.open_breached > 0 && 'font-semibold text-red-700')}>
        {m.open_breached}
      </TableCell>
    </TableRow>
  )
}

export function MetricsPage() {
  const user = useCurrentUser()
  const [period, setPeriod] = useState<Period>('30')
  const [from, to] = useMemo(() => range(period), [period])
  const { data, isLoading } = useMetrics(from, to)
  const team = data?.team

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Métricas de atendimento</h1>
          <p className="text-sm text-muted-foreground">
            {user.role === 'admin' ? 'Desempenho por operador e cumprimento de SLA' : 'Seus números e o total da equipe'}
          </p>
        </div>
        <Select value={period} onValueChange={(v) => setPeriod(v as Period)}>
          <SelectTrigger className="w-44" aria-label="Período">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            {(Object.keys(PERIODS) as Period[]).map((p) => (
              <SelectItem key={p} value={p}>
                {PERIODS[p]}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Kpi label="Resolvidos" value={team ? team.resolved : '–'} hint={team ? `${team.reopened} reaberto(s)` : undefined} />
        <Kpi
          label="1ª resposta (média)"
          value={team ? formatMinutes(team.avg_first_response_minutes) : '–'}
          hint={team?.first_response_sla_pct != null ? `${team.first_response_sla_pct.toLocaleString('pt-BR')}% no SLA` : undefined}
        />
        <Kpi
          label="Resolução (média)"
          value={team ? formatMinutes(team.avg_resolution_minutes) : '–'}
          hint={team?.resolution_sla_pct != null ? `${team.resolution_sla_pct.toLocaleString('pt-BR')}% no SLA` : undefined}
        />
        <Kpi
          label="Fila agora"
          value={team ? team.open_assigned : '–'}
          hint={team ? `${team.open_breached} com SLA estourado` : undefined}
        />
      </div>

      <div className="rounded-xl border bg-card shadow-xs">
        <Table>
          <TableHeader>
            <TableRow className="hover:bg-transparent">
              <TableHead>Operador</TableHead>
              <TableHead className="text-right">1ªs respostas</TableHead>
              <TableHead className="text-right">Tempo médio</TableHead>
              <TableHead>No SLA</TableHead>
              <TableHead className="text-right">Resolvidos</TableHead>
              <TableHead className="text-right">Tempo médio</TableHead>
              <TableHead>No SLA</TableHead>
              <TableHead className="text-right">Reabertos</TableHead>
              <TableHead className="text-right">Na fila</TableHead>
              <TableHead className="text-right">Estourados</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {isLoading && (
              <TableRow>
                <TableCell colSpan={10}>
                  <Skeleton className="h-5 w-full" />
                </TableCell>
              </TableRow>
            )}
            {data?.operators.map((m) => <Row key={m.user!.id} m={m} />)}
            {team && <Row m={team} highlight />}
          </TableBody>
        </Table>
      </div>

      <p className="flex items-start gap-2 text-xs text-muted-foreground">
        <Info className="mt-0.5 size-3.5 shrink-0" />
        Tempos em horário útil, descontando o período "Aguardando usuário". A 1ª resposta conta para quem respondeu primeiro,
        a resolução para quem resolveu; reabertos, fila e estourados contam para o responsável atual. "Na fila" e
        "Estourados" mostram a situação de agora, independente do período.
      </p>
    </div>
  )
}
