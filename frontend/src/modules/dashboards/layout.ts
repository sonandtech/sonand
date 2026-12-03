import type { Widget, WidgetType } from './types'

/** Painel inicial de quem ainda não personalizou nada. */
export function defaultWidgets(staff: boolean, payables = false): Widget[] {
  const base: Omit<Widget, 'id'>[] = staff
    ? [
        { type: 'tickets_overview', size: 'l' },
        { type: 'tickets_trend', size: 'm', period: 30 },
        { type: 'tickets_by_category', size: 's', period: 30 },
        { type: 'my_queue', size: 'm' },
        { type: 'payables', size: 's' },
        { type: 'inventory', size: 's' },
        { type: 'access', size: 's' },
        { type: 'tickets_by_priority', size: 's', period: 30 },
      ]
    : [
        { type: 'recent_tickets', size: 'm' },
        { type: 'my_access', size: 's' },
        { type: 'tickets_trend', size: 'l', period: 90 },
        { type: 'payables', size: 's' },
      ]
  // Contas a Pagar só para quem o admin liberou
  const list = payables ? base : base.filter((w) => w.type !== 'payables')
  return list.map((w, i) => ({ ...w, id: `w${i + 1}` }))
}

/** Identificador livre para um widget novo (w1, w2…). */
export function nextWidgetId(widgets: Widget[]): string {
  const used = new Set(widgets.map((w) => w.id))
  let n = widgets.length + 1
  while (used.has(`w${n}`)) n++
  return `w${n}`
}

export function moveWidget(widgets: Widget[], from: number, to: number): Widget[] {
  if (from === to || from < 0 || to < 0 || from >= widgets.length || to >= widgets.length) return widgets
  const next = [...widgets]
  const [w] = next.splice(from, 1)
  next.splice(to, 0, w)
  return next
}

export function addWidget(widgets: Widget[], type: WidgetType, size: Widget['size'], period?: Widget['period']): Widget[] {
  return [...widgets, { id: nextWidgetId(widgets), type, size, ...(period ? { period } : {}) }]
}
