import type { Category, EventType, Priority, SlaState, Status } from './types'

export const CATEGORY_LABEL: Record<Category, string> = {
  equipment_request: 'Pedido de equipamento',
  technical_issue: 'Problema técnico',
  system_access: 'Acesso a sistema',
  physical_access: 'Acesso físico',
  other: 'Outros',
}

export const PRIORITY_LABEL: Record<Priority, string> = {
  low: 'Baixa',
  medium: 'Média',
  high: 'Alta',
}

export const STATUS_LABEL: Record<Status, string> = {
  open: 'Aberto',
  in_progress: 'Em andamento',
  waiting_user: 'Aguardando usuário',
  resolved: 'Resolvido',
  closed: 'Fechado',
}

/** Rótulo da ação que leva ao status (botões da TI). */
export const STATUS_ACTION: Record<Status, string> = {
  open: 'Reabrir',
  in_progress: 'Iniciar atendimento',
  waiting_user: 'Aguardar usuário',
  resolved: 'Marcar como resolvido',
  closed: 'Fechar chamado',
}

export const STATUS_STYLE: Record<Status, string> = {
  open: 'bg-accent text-accent-foreground border-primary/20',
  in_progress: 'bg-violet-50 text-violet-800 border-violet-200',
  waiting_user: 'bg-amber-50 text-amber-800 border-amber-200',
  resolved: 'bg-emerald-50 text-emerald-800 border-emerald-200',
  closed: 'bg-zinc-100 text-zinc-600 border-zinc-200',
}

export const PRIORITY_STYLE: Record<Priority, string> = {
  low: 'text-zinc-500',
  medium: 'text-amber-700',
  high: 'text-red-700',
}

export const CATEGORIES = Object.keys(CATEGORY_LABEL) as Category[]
export const PRIORITIES = Object.keys(PRIORITY_LABEL) as Priority[]
export const STATUSES = Object.keys(STATUS_LABEL) as Status[]

export function describeEvent(type: EventType, from: string | null, to: string | null, actorName?: string): string {
  switch (type) {
    case 'created':
      return 'abriu o chamado'
    case 'status_changed':
      return from === 'resolved' && to === 'open'
        ? 'reabriu o chamado'
        : `alterou o status de ${STATUS_LABEL[from as Status] ?? from} para ${STATUS_LABEL[to as Status] ?? to}`
    case 'assignee_changed':
      if (!to) return `removeu ${from} como responsável`
      if (to === actorName) return from ? `assumiu o chamado (antes com ${from})` : 'assumiu o chamado'
      return from ? `transferiu de ${from} para ${to}` : `atribuiu a ${to}`
    case 'priority_changed':
      return `alterou a prioridade de ${PRIORITY_LABEL[from as Priority] ?? from} para ${PRIORITY_LABEL[to as Priority] ?? to}`
    case 'category_changed':
      return `alterou a categoria para ${CATEGORY_LABEL[to as Category] ?? to}`
    case 'department_changed':
      return `transferiu do setor ${from} para ${to}`
  }
}

export const ACCEPTED_FILES = 'image/png,image/jpeg,image/gif,image/webp,application/pdf'
export const MAX_FILE_BYTES = 10 * 1024 * 1024

export const SLA_LABEL: Record<SlaState, string> = {
  none: 'Sem SLA',
  ok: 'No prazo',
  due_soon: 'Vence em breve',
  breached: 'Estourado',
  paused: 'Pausado',
  met: 'Cumprido',
}

export const SLA_STYLE: Record<SlaState, string> = {
  none: 'text-muted-foreground',
  ok: 'text-emerald-700',
  due_soon: 'text-amber-700',
  breached: 'text-red-700',
  paused: 'text-zinc-500',
  met: 'text-emerald-700',
}

export const WEEKDAYS = ['Seg', 'Ter', 'Qua', 'Qui', 'Sex', 'Sáb', 'Dom']
