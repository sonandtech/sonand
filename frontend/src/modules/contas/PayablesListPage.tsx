import { useEffect, useMemo, useRef, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import {
  AlertTriangle,
  CalendarClock,
  CheckCircle2,
  FileUp,
  FlaskConical,
  Inbox,
  Loader2,
  Mail,
  Plus,
  ReceiptText,
  RefreshCw,
  Search,
  Settings2,
  ShieldCheck,
  Wallet,
  X,
} from 'lucide-react'
import { toast } from 'sonner'
import { StatCard } from '@/components/StatCard'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Skeleton } from '@/components/ui/skeleton'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { useCurrentUser } from '@/lib/auth'
import { cn } from '@/lib/utils'
import { AccessCard } from './AccessCard'
import { useBills, useImportBill, usePayablesSettings, usePayablesSummary, useSync } from './api'
import { BillForm } from './BillForm'
import { formatBRL, formatDay, statusOf } from './format'
import { MailboxCard } from './MailboxCard'
import type { BillFilters } from './types'

const VIEWS: { key: string; label: string; filters: BillFilters }[] = [
  { key: 'pending', label: 'Pendentes', filters: { status: ['to_review', 'open'] } },
  { key: 'review', label: 'A conferir', filters: { status: ['to_review'] } },
  { key: 'overdue', label: 'Vencidas', filters: { overdue: true } },
  { key: 'paid', label: 'Pagas', filters: { status: ['paid'] } },
  { key: 'canceled', label: 'Canceladas', filters: { status: ['canceled'] } },
  { key: 'all', label: 'Todas', filters: {} },
]

const SOURCE_ICON = { email: Mail, upload: FileUp, manual: ReceiptText } as const

export function PayablesListPage() {
  const user = useCurrentUser()
  const navigate = useNavigate()
  const [params, setParams] = useSearchParams()
  const view = VIEWS.find((v) => v.key === params.get('ver')) ?? VIEWS[0]
  const [search, setSearch] = useState(params.get('q') ?? '')
  const [panel, setPanel] = useState<'new' | 'mailbox' | 'access' | null>(null)
  const admin = user.role === 'admin'
  const q = params.get('q') ?? undefined
  const filters = useMemo(() => ({ ...view.filters, q }), [view, q])
  const { data: bills, isLoading } = useBills(filters)
  const { data: summary } = usePayablesSummary()
  const { data: settings } = usePayablesSettings()
  const sync = useSync()
  const upload = useImportBill()
  const fileInput = useRef<HTMLInputElement>(null)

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

  const runSync = () =>
    sync.mutate(undefined, {
      onSuccess: (r) =>
        r.error
          ? toast.error(r.error)
          : toast.success(r.imported ? `${r.imported} conta(s) nova(s) importada(s)` : 'Nenhuma conta nova na caixa'),
      onError: (e) => toast.error(e.message),
    })

  const onFile = (file?: File) => {
    if (!file) return
    upload.mutate(file, {
      onSuccess: (b) => {
        toast.success('PDF importado — confira os dados')
        navigate(`/contas/${b.id}`)
      },
      onError: (e) => toast.error(e.message),
    })
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-3xl font-semibold">Contas a Pagar</h1>
          <p className="text-sm text-muted-foreground">Boletos e faturas lidos da caixa de e-mail. Visível só para quem o admin liberar.</p>
        </div>
        <div className="flex flex-wrap gap-2">
          {admin && (
            <Button variant="outline" onClick={() => setPanel(panel === 'access' ? null : 'access')} aria-pressed={panel === 'access'}>
              <ShieldCheck /> Quem acessa
            </Button>
          )}
          <Button variant="outline" onClick={() => setPanel(panel === 'mailbox' ? null : 'mailbox')} aria-pressed={panel === 'mailbox'}>
            <Settings2 /> Caixa de e-mail
          </Button>
          <input ref={fileInput} type="file" accept="application/pdf" hidden onChange={(e) => onFile(e.target.files?.[0])} data-testid="pdf-input" />
          <Button variant="outline" onClick={() => fileInput.current?.click()} disabled={upload.isPending}>
            {upload.isPending ? <Loader2 className="animate-spin" /> : <FileUp />} Importar PDF
          </Button>
          <Button variant="outline" onClick={() => setPanel(panel === 'new' ? null : 'new')} aria-pressed={panel === 'new'}>
            <Plus /> Nova conta
          </Button>
          <Button onClick={runSync} disabled={sync.isPending}>
            {sync.isPending ? <Loader2 className="animate-spin" /> : <RefreshCw />} Ler e-mails
          </Button>
        </div>
      </div>

      {settings?.integration === 'simulated' && (
        <div className="flex items-start gap-2 rounded-lg border border-sky-200 bg-sky-50 p-3 text-sm text-sky-900">
          <FlaskConical className="mt-0.5 size-4 shrink-0" />
          <span>
            <strong>Modo simulado.</strong> “Ler e-mails” traz boletos de exemplo em vez da caixa real. Importar PDF e
            cadastrar à mão funcionam normalmente.
          </span>
        </div>
      )}

      {panel === 'access' && admin && <AccessCard />}
      {panel === 'mailbox' && settings && <MailboxCard settings={settings} admin={admin} />}
      {panel === 'new' && (
        <Card>
          <CardHeader>
            <CardTitle>Nova conta</CardTitle>
          </CardHeader>
          <CardContent>
            <BillForm onDone={(b) => navigate(`/contas/${b.id}`)} />
          </CardContent>
        </Card>
      )}

      <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-5">
        <StatCard
          label="A conferir"
          value={summary?.to_review}
          icon={Inbox}
          tone="text-amber-700 bg-amber-50"
          active={view.key === 'review'}
          onClick={() => set('ver', view.key === 'review' ? undefined : 'review')}
        />
        <StatCard label={`A pagar · ${summary?.open.count ?? '–'}`} value={summary && formatBRL(summary.open.total)} icon={Wallet} />
        <StatCard
          label={`Vencidas · ${summary?.overdue.count ?? '–'}`}
          value={summary && formatBRL(summary.overdue.total)}
          icon={AlertTriangle}
          tone="text-red-700 bg-red-50"
          alert={(summary?.overdue.count ?? 0) > 0}
          active={view.key === 'overdue'}
          onClick={() => set('ver', view.key === 'overdue' ? undefined : 'overdue')}
        />
        <StatCard
          label={`Vencem em 7 dias · ${summary?.due_7d.count ?? '–'}`}
          value={summary && formatBRL(summary.due_7d.total)}
          icon={CalendarClock}
          tone="text-sky-700 bg-sky-50"
        />
        <StatCard
          label={`Pagas no mês · ${summary?.paid_month.count ?? '–'}`}
          value={summary && formatBRL(summary.paid_month.total)}
          icon={CheckCircle2}
          tone="text-emerald-700 bg-emerald-50"
        />
      </div>

      <div className="flex flex-wrap items-center gap-2">
        <div className="relative min-w-52 flex-1">
          <Search className="absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            className="pl-9"
            placeholder="Fornecedor, descrição, CNPJ ou linha digitável"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            aria-label="Buscar contas"
          />
        </div>
        <div className="flex flex-wrap gap-1 rounded-lg bg-muted p-1">
          {VIEWS.map((v) => (
            <button
              key={v.key}
              type="button"
              aria-pressed={view.key === v.key}
              onClick={() => set('ver', v.key === 'pending' ? undefined : v.key)}
              className={cn('rounded-md px-3 py-1 text-sm font-medium', view.key === v.key ? 'bg-card shadow-xs' : 'text-muted-foreground')}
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
        ) : !bills?.length ? (
          <div className="flex flex-col items-center gap-2 py-16 text-center">
            <ReceiptText className="size-8 text-muted-foreground" />
            <p className="font-medium">Nenhuma conta aqui</p>
            <p className="text-sm text-muted-foreground">Use “Ler e-mails”, importe um PDF ou cadastre à mão.</p>
          </div>
        ) : (
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Fornecedor</TableHead>
                <TableHead>Vencimento</TableHead>
                <TableHead className="text-right">Valor</TableHead>
                <TableHead>Situação</TableHead>
                <TableHead className="w-8" />
              </TableRow>
            </TableHeader>
            <TableBody>
              {bills.map((b) => {
                const s = statusOf(b)
                const Icon = SOURCE_ICON[b.source]
                return (
                  <TableRow key={b.id} className="cursor-pointer" onClick={() => navigate(`/contas/${b.id}`)}>
                    <TableCell>
                      <Link to={`/contas/${b.id}`} className="font-medium hover:underline" onClick={(e) => e.stopPropagation()}>
                        {b.supplier_name ?? 'Fornecedor não identificado'}
                      </Link>
                      <div className="max-w-md truncate text-xs text-muted-foreground">{b.description ?? b.email_subject ?? ''}</div>
                    </TableCell>
                    <TableCell className={cn('whitespace-nowrap tabular-nums', b.overdue && 'font-medium text-red-700')}>
                      {formatDay(b.due_date)}
                    </TableCell>
                    <TableCell className="text-right font-medium whitespace-nowrap tabular-nums">{formatBRL(b.amount)}</TableCell>
                    <TableCell>
                      <Badge variant="outline" className={s.className}>
                        {s.label}
                      </Badge>
                      {b.warnings.length > 0 && b.status === 'to_review' && (
                        <AlertTriangle className="ml-1.5 inline size-3.5 text-amber-600" aria-label="Há avisos na leitura" />
                      )}
                    </TableCell>
                    <TableCell>
                      <Icon className="size-4 text-muted-foreground" aria-label={b.source} />
                    </TableCell>
                  </TableRow>
                )
              })}
            </TableBody>
          </Table>
        )}
      </div>
    </div>
  )
}
