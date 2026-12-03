import {
  AlarmClock,
  BarChart3,
  Boxes,
  Flag,
  KeyRound,
  LayoutGrid,
  ListTodo,
  Receipt,
  ShieldCheck,
  Ticket,
  TrendingUp,
  type LucideIcon,
} from 'lucide-react'
import { isStaff, type User } from '@/lib/types'
import type { WidgetSize, WidgetType } from './types'

export interface WidgetInfo {
  title: string
  description: string
  icon: LucideIcon
  /** animação do ícone no hover */
  anim: string
  staffOnly?: boolean
  /** depende da liberação de Contas a Pagar (admin define quem vê) */
  payables?: boolean
  size: WidgetSize
  /** aceita período (7/30/90 dias) */
  period?: boolean
  /** tem visão em tabela (gráficos) */
  table?: boolean
  group: 'Chamados' | 'Operação' | 'Financeiro' | 'Pessoal'
}

export const WIDGETS: Record<WidgetType, WidgetInfo> = {
  tickets_overview: {
    title: 'Resumo dos chamados',
    description: 'Abertos, em andamento, aguardando, resolvidos hoje e SLA estourado.',
    icon: LayoutGrid,
    anim: 'group-hover:animate-pop',
    staffOnly: true,
    size: 'l',
    group: 'Chamados',
  },
  tickets_trend: {
    title: 'Abertos x resolvidos',
    description: 'Evolução diária no período.',
    icon: TrendingUp,
    anim: 'group-hover:animate-hop',
    size: 'm',
    period: true,
    table: true,
    group: 'Chamados',
  },
  tickets_by_category: {
    title: 'Chamados por categoria',
    description: 'O que mais chega para a TI.',
    icon: BarChart3,
    anim: 'group-hover:animate-hop',
    size: 's',
    period: true,
    group: 'Chamados',
  },
  tickets_by_priority: {
    title: 'Chamados por prioridade',
    description: 'Alta, média e baixa no período.',
    icon: Flag,
    anim: 'group-hover:animate-wiggle',
    size: 's',
    period: true,
    group: 'Chamados',
  },
  tickets_sla: {
    title: 'SLA estourado',
    description: 'Chamados fora do prazo, do mais atrasado ao menos.',
    icon: AlarmClock,
    anim: 'group-hover:animate-ring',
    staffOnly: true,
    size: 'm',
    group: 'Chamados',
  },
  my_queue: {
    title: 'Minha fila',
    description: 'Chamados atribuídos a você, pelo prazo.',
    icon: ListTodo,
    anim: 'group-hover:animate-nudge',
    staffOnly: true,
    size: 'm',
    group: 'Chamados',
  },
  recent_tickets: {
    title: 'Chamados recentes',
    description: 'Os últimos atualizados.',
    icon: Ticket,
    anim: 'group-hover:animate-wiggle',
    size: 'm',
    group: 'Chamados',
  },
  inventory: {
    title: 'Estoque',
    description: 'Itens abaixo do mínimo e saídas do mês.',
    icon: Boxes,
    anim: 'group-hover:animate-hop',
    staffOnly: true,
    size: 's',
    group: 'Operação',
  },
  access: {
    title: 'Acessos',
    description: 'Ativos, com falha e vencendo.',
    icon: KeyRound,
    anim: 'group-hover:animate-turn',
    staffOnly: true,
    size: 's',
    group: 'Operação',
  },
  payables: {
    title: 'Contas a pagar',
    description: 'Vencidas, a vencer e a conferir.',
    icon: Receipt,
    anim: 'group-hover:animate-nudge',
    payables: true,
    size: 's',
    group: 'Financeiro',
  },
  my_access: {
    title: 'Meus acessos',
    description: 'Portas e sistemas liberados para você.',
    icon: ShieldCheck,
    anim: 'group-hover:animate-pop',
    size: 's',
    group: 'Pessoal',
  },
}

export const WIDGET_TYPES = Object.keys(WIDGETS) as WidgetType[]

export const SIZE_LABEL: Record<WidgetSize, string> = { s: 'Pequeno', m: 'Médio', l: 'Largura toda' }

/** O widget pode aparecer para esta pessoa? (a API recusa os demais) */
export function canUseWidget(type: WidgetType, user: Pick<User, 'role' | 'can_payables'>): boolean {
  const info = WIDGETS[type]
  if (info.staffOnly && !isStaff(user)) return false
  if (info.payables && !user.can_payables) return false
  return true
}
