import { useEffect, useState, type ReactNode } from 'react'
import { Link, useParams } from 'react-router-dom'
import { AlertTriangle, ArrowLeft, Check, Copy, Loader2 } from 'lucide-react'
import { toast } from 'sonner'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Skeleton } from '@/components/ui/skeleton'
import { apiBlob } from '@/lib/api'
import { formatDateTime } from '@/lib/format'
import { useBill, useSaveBill } from './api'
import { BillForm } from './BillForm'
import { formatBRL, formatCNPJ, formatDay, parseBRL, statusOf, toInputBRL } from './format'
import type { Bill, BillInput } from './types'

export function BillPage() {
  const id = Number(useParams().id)
  const { data: bill, isLoading, error } = useBill(id)

  if (isLoading) return <Skeleton className="h-64" />
  if (error || !bill)
    return (
      <div className="py-16 text-center text-sm text-muted-foreground">
        {error?.message ?? 'Conta não encontrada.'}{' '}
        <Link to="/contas" className="text-primary hover:underline">
          Voltar
        </Link>
      </div>
    )
  const s = statusOf(bill)
  return (
    <div className="space-y-6">
      <Link to="/contas" className="inline-flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground">
        <ArrowLeft className="size-4" /> Contas a Pagar
      </Link>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-2xl font-semibold tracking-tight">{bill.supplier_name ?? 'Fornecedor não identificado'}</h1>
            <Badge variant="outline" className={s.className}>
              {s.label}
            </Badge>
          </div>
          <p className="text-sm text-muted-foreground">
            {formatBRL(bill.amount)} · vence {formatDay(bill.due_date)}
            {bill.supplier_document && ` · ${formatCNPJ(bill.supplier_document)}`}
          </p>
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_20rem]">
        <div className="min-w-0 space-y-6">
          {bill.warnings.length > 0 && (
            <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900">
              <div className="mb-1 flex items-center gap-1.5 font-medium">
                <AlertTriangle className="size-4" /> Confira antes de aprovar
              </div>
              <ul className="list-disc pl-5">
                {bill.warnings.map((w) => (
                  <li key={w}>{w}</li>
                ))}
              </ul>
            </div>
          )}
          {bill.barcode_formatted && <BarcodeBox line={bill.barcode_formatted} digits={bill.barcode!} />}
          <Card>
            <CardHeader>
              <CardTitle>Dados da conta</CardTitle>
            </CardHeader>
            <CardContent>
              <BillForm key={bill.updated_at} bill={bill} />
            </CardContent>
          </Card>
          {bill.file_name && <PdfPreview bill={bill} />}
        </div>
        <div className="space-y-4">
          <StatusCard bill={bill} />
          <Card className="gap-3">
            <CardHeader>
              <CardTitle className="text-sm">Origem</CardTitle>
            </CardHeader>
            <CardContent>
              <dl className="space-y-3 text-sm">
                {bill.source === 'email' ? (
                  <>
                    <Field label="E-mail de">{bill.email_from}</Field>
                    <Field label="Assunto">{bill.email_subject}</Field>
                    <Field label="Recebido em">{formatDateTime(bill.received_at)}</Field>
                  </>
                ) : (
                  <Field label={bill.source === 'upload' ? 'PDF enviado por' : 'Cadastrada por'}>
                    {bill.created_by?.name ?? '—'} em {formatDateTime(bill.created_at)}
                  </Field>
                )}
                {bill.paid_at && (
                  <Field label="Pagamento">
                    {formatDay(bill.paid_at)} · {formatBRL(bill.paid_amount)}
                    {bill.paid_by && <div className="text-xs text-muted-foreground">por {bill.paid_by.name}</div>}
                  </Field>
                )}
              </dl>
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  )
}

function Field({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="space-y-0.5">
      <dt className="text-xs font-medium text-muted-foreground">{label}</dt>
      <dd className="break-words">{children}</dd>
    </div>
  )
}

function BarcodeBox({ line, digits }: { line: string; digits: string }) {
  const [copied, setCopied] = useState(false)
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(digits)
      setCopied(true)
      setTimeout(() => setCopied(false), 2000)
    } catch {
      toast.error('Não foi possível copiar')
    }
  }
  return (
    <div className="flex flex-wrap items-center gap-3 rounded-xl border bg-card p-4">
      <div className="min-w-0 flex-1">
        <div className="text-xs font-medium text-muted-foreground">Linha digitável</div>
        <div className="font-mono text-sm break-all">{line}</div>
      </div>
      <Button variant="outline" size="sm" onClick={copy}>
        {copied ? <Check /> : <Copy />} {copied ? 'Copiada' : 'Copiar'}
      </Button>
    </div>
  )
}

function StatusCard({ bill }: { bill: Bill }) {
  const save = useSaveBill(bill.id)
  const [paying, setPaying] = useState(false)
  const [paidAt, setPaidAt] = useState(new Date().toLocaleDateString('sv-SE', { timeZone: 'America/Sao_Paulo' }))
  const [paidAmount, setPaidAmount] = useState(toInputBRL(bill.amount))

  const change = (data: BillInput, msg: string) =>
    save.mutate(data, {
      onSuccess: () => {
        toast.success(msg)
        setPaying(false)
      },
      onError: (e) => toast.error(e.message),
    })

  const busy = save.isPending
  return (
    <Card className="gap-3">
      <CardHeader>
        <CardTitle className="text-sm">Ações</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-2">
        {bill.status === 'to_review' && (
          <Button disabled={busy} onClick={() => change({ status: 'open' }, 'Conta conferida — agora está a pagar')}>
            <Check /> Dados conferidos
          </Button>
        )}
        {(bill.status === 'to_review' || bill.status === 'open') &&
          (paying ? (
            <div className="space-y-2 rounded-lg border p-3">
              <div className="space-y-1">
                <Label htmlFor="paid-at">Pago em</Label>
                <Input id="paid-at" type="date" value={paidAt} onChange={(e) => setPaidAt(e.target.value)} />
              </div>
              <div className="space-y-1">
                <Label htmlFor="paid-amount">Valor pago (R$)</Label>
                <Input id="paid-amount" value={paidAmount} onChange={(e) => setPaidAmount(e.target.value)} inputMode="decimal" />
              </div>
              <div className="flex gap-2">
                <Button variant="ghost" size="sm" onClick={() => setPaying(false)}>
                  Cancelar
                </Button>
                <Button
                  size="sm"
                  className="flex-1"
                  disabled={busy}
                  onClick={() => {
                    const amount = parseBRL(paidAmount)
                    if (!amount) return toast.error('Valor pago inválido')
                    change({ status: 'paid', paid_at: paidAt, paid_amount: amount }, 'Pagamento registrado')
                  }}
                >
                  {busy && <Loader2 className="animate-spin" />} Confirmar pagamento
                </Button>
              </div>
            </div>
          ) : (
            <Button variant={bill.status === 'open' ? 'default' : 'outline'} disabled={busy} onClick={() => setPaying(true)}>
              Registrar pagamento
            </Button>
          ))}
        {bill.status === 'paid' && (
          <Button variant="outline" disabled={busy} onClick={() => change({ status: 'open' }, 'Pagamento estornado')}>
            Estornar pagamento
          </Button>
        )}
        {bill.status === 'canceled' && (
          <Button variant="outline" disabled={busy} onClick={() => change({ status: 'open' }, 'Conta reaberta')}>
            Reabrir conta
          </Button>
        )}
        {(bill.status === 'to_review' || bill.status === 'open') && !paying && (
          <Button variant="ghost" className="text-destructive" disabled={busy} onClick={() => change({ status: 'canceled' }, 'Conta cancelada')}>
            Cancelar conta
          </Button>
        )}
      </CardContent>
    </Card>
  )
}

function PdfPreview({ bill }: { bill: Bill }) {
  const [url, setUrl] = useState<string | null>(null)
  const [failed, setFailed] = useState(false)
  useEffect(() => {
    let alive = true
    let made: string | null = null
    apiBlob(`/payables/bills/${bill.id}/file`)
      .then((blob) => {
        made = URL.createObjectURL(new Blob([blob], { type: 'application/pdf' }))
        if (alive) setUrl(made)
      })
      .catch(() => alive && setFailed(true))
    return () => {
      alive = false
      if (made) URL.revokeObjectURL(made)
    }
  }, [bill.id])
  return (
    <Card>
      <CardHeader className="flex-row items-center justify-between">
        <CardTitle>{bill.file_name}</CardTitle>
        {url && (
          <a href={url} target="_blank" rel="noreferrer" className="text-sm text-primary hover:underline">
            Abrir em nova aba
          </a>
        )}
      </CardHeader>
      <CardContent>
        {failed ? (
          <p className="text-sm text-muted-foreground">Não foi possível carregar o PDF.</p>
        ) : url ? (
          <object data={url} type="application/pdf" className="h-[32rem] w-full rounded-md border" aria-label="Documento da conta">
            <a href={url} target="_blank" rel="noreferrer" className="text-sm text-primary">
              Abrir PDF
            </a>
          </object>
        ) : (
          <Skeleton className="h-64" />
        )}
      </CardContent>
    </Card>
  )
}
