import type { Status } from './types'

/** Abas de status da lista de chamados (também aparecem no menu lateral). */
export const STATUS_TABS: { key: string; label: string }[] = [
  { key: '', label: 'Todos' },
  { key: 'open', label: 'Abertos' },
  { key: 'in_progress', label: 'Em andamento' },
  { key: 'waiting_user', label: 'Aguardando' },
  { key: 'resolved', label: 'Resolvidos' },
]

const GROUPS: Record<string, Status[]> = {
  active: ['open', 'in_progress', 'waiting_user'],
  resolved: ['resolved', 'closed'],
}

/** Valor de `?status=` → lista enviada à API. */
export function statusesFor(param: string): Status[] | undefined {
  if (!param) return undefined
  return GROUPS[param] ?? [param as Status]
}

export type DatePreset = 'today' | '7d' | '30d' | 'month'

export const DATE_PRESETS: { key: DatePreset; label: string }[] = [
  { key: 'today', label: 'Hoje' },
  { key: '7d', label: 'Últimos 7 dias' },
  { key: '30d', label: 'Últimos 30 dias' },
  { key: 'month', label: 'Este mês' },
]

/** Data local no formato AAAA-MM-DD (o que `<input type="date">` e a API usam). */
export function isoDay(d: Date): string {
  const p = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`
}

export function presetRange(preset: DatePreset, today = new Date()): { from: string; to: string } {
  const start = new Date(today)
  if (preset === '7d') start.setDate(start.getDate() - 6)
  if (preset === '30d') start.setDate(start.getDate() - 29)
  if (preset === 'month') start.setDate(1)
  return { from: isoDay(start), to: isoDay(today) }
}

/** Texto curto do período escolhido, para o botão de data. */
export function rangeLabel(from?: string | null, to?: string | null): string | null {
  const br = (s: string) => s.split('-').reverse().slice(0, 2).join('/')
  if (from && to) return from === to ? br(from) : `${br(from)} – ${br(to)}`
  if (from) return `desde ${br(from)}`
  if (to) return `até ${br(to)}`
  return null
}
