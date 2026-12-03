export type WidgetType =
  | 'tickets_overview'
  | 'tickets_sla'
  | 'tickets_trend'
  | 'tickets_by_category'
  | 'tickets_by_priority'
  | 'recent_tickets'
  | 'my_queue'
  | 'inventory'
  | 'payables'
  | 'access'
  | 'my_access'

/** s = 1/3, m = 2/3, l = largura toda (no computador) */
export type WidgetSize = 's' | 'm' | 'l'
export type Period = 7 | 30 | 90

export interface Widget {
  id: string
  type: WidgetType
  size: WidgetSize
  period?: Period
}

export interface Dashboard {
  id: number
  name: string
  widgets: Widget[]
  position: number
  updated_at: string
}

export interface TicketStats {
  days: number
  opened: number
  resolved: number
  by_category: Record<string, number>
  by_priority: Record<string, number>
  trend: { day: string; opened: number; resolved: number }[]
}
