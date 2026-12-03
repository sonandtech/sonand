import type { Bill, BillStatus } from './types'

const brl = new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' })

export function formatBRL(value: string | number | null | undefined): string {
  if (value === null || value === undefined || value === '') return '—'
  return brl.format(Number(value))
}

/** "2026-12-09" → "09/12/2026" (data pura, sem fuso). */
export function formatDay(iso: string | null | undefined): string {
  if (!iso) return '—'
  const [y, m, d] = iso.slice(0, 10).split('-')
  return `${d}/${m}/${y}`
}

/** "1.234,56" / "1234.56" / "1234,5" → "1234.56" (formato da API); null se inválido. */
export function parseBRL(input: string): string | null {
  let s = input.replace(/[R$\s]/g, '')
  if (!s) return null
  if (s.includes(',')) s = s.replace(/\./g, '').replace(',', '.')
  const n = Number(s)
  return Number.isFinite(n) && n > 0 ? n.toFixed(2) : null
}

/** Valor da API para o campo do formulário: "1234.5" → "1.234,50". */
export function toInputBRL(value: string | null): string {
  if (!value) return ''
  return new Intl.NumberFormat('pt-BR', { minimumFractionDigits: 2, maximumFractionDigits: 2 }).format(Number(value))
}

export function formatCNPJ(d: string | null): string {
  if (!d) return '—'
  if (d.length === 14) return `${d.slice(0, 2)}.${d.slice(2, 5)}.${d.slice(5, 8)}/${d.slice(8, 12)}-${d.slice(12)}`
  if (d.length === 11) return `${d.slice(0, 3)}.${d.slice(3, 6)}.${d.slice(6, 9)}-${d.slice(9)}`
  return d
}

export const STATUS_INFO: Record<BillStatus, { label: string; className: string }> = {
  to_review: { label: 'A conferir', className: 'bg-amber-50 text-amber-800 border-amber-200' },
  open: { label: 'A pagar', className: 'bg-sky-50 text-sky-800 border-sky-200' },
  paid: { label: 'Paga', className: 'bg-emerald-50 text-emerald-700 border-emerald-200' },
  canceled: { label: 'Cancelada', className: 'bg-muted text-muted-foreground' },
}

export function statusOf(bill: Pick<Bill, 'status' | 'overdue'>) {
  if (!bill.overdue) return STATUS_INFO[bill.status]
  const label = bill.status === 'to_review' ? 'Vencida · a conferir' : 'Vencida'
  return { label, className: 'bg-red-50 text-red-700 border-red-200' }
}
