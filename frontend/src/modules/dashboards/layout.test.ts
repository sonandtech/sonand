import { describe, expect, it } from 'vitest'
import { addWidget, defaultWidgets, moveWidget, nextWidgetId } from './layout'

describe('layout dos painéis', () => {
  it('painel padrão varia com o perfil', () => {
    const staff = defaultWidgets(true)
    expect(staff[0].type).toBe('tickets_overview')
    expect(new Set(staff.map((w) => w.id)).size).toBe(staff.length)
    expect(defaultWidgets(false).map((w) => w.type)).not.toContain('payables')
    expect(defaultWidgets(true).map((w) => w.type)).not.toContain('payables')
    expect(defaultWidgets(true, true).map((w) => w.type)).toContain('payables')
  })

  it('move widgets sem perder nenhum', () => {
    const w = defaultWidgets(true).slice(0, 3)
    expect(moveWidget(w, 0, 2).map((x) => x.id)).toEqual(['w2', 'w3', 'w1'])
    expect(moveWidget(w, 2, 0).map((x) => x.id)).toEqual(['w3', 'w1', 'w2'])
    expect(moveWidget(w, 0, 5)).toBe(w)
  })

  it('gera ids livres ao adicionar', () => {
    const w = [{ id: 'w2', type: 'inventory' as const, size: 's' as const }]
    expect(nextWidgetId(w)).toBe('w3')
    const added = addWidget(w, 'tickets_trend', 'm', 30)
    expect(added[1]).toEqual({ id: 'w3', type: 'tickets_trend', size: 'm', period: 30 })
    expect(addWidget([], 'payables', 's')[0]).toEqual({ id: 'w1', type: 'payables', size: 's' })
  })
})
