import { describe, expect, it } from 'vitest'
import { presetRange, rangeLabel, statusesFor } from './filters'

describe('statusesFor', () => {
  it('agrupa resolvidos e fechados', () => {
    expect(statusesFor('resolved')).toEqual(['resolved', 'closed'])
    expect(statusesFor('active')).toEqual(['open', 'in_progress', 'waiting_user'])
    expect(statusesFor('open')).toEqual(['open'])
    expect(statusesFor('')).toBeUndefined()
  })
})

describe('datas', () => {
  const today = new Date(2026, 11, 3)
  it('calcula os atalhos de período', () => {
    expect(presetRange('today', today)).toEqual({ from: '2026-12-03', to: '2026-12-03' })
    expect(presetRange('7d', today)).toEqual({ from: '2026-11-27', to: '2026-12-03' })
    expect(presetRange('30d', today)).toEqual({ from: '2026-11-04', to: '2026-12-03' })
    expect(presetRange('month', today)).toEqual({ from: '2026-12-01', to: '2026-12-03' })
  })
  it('resume o período', () => {
    expect(rangeLabel('2026-11-27', '2026-12-03')).toBe('27/11 – 03/12')
    expect(rangeLabel('2026-12-03', '2026-12-03')).toBe('03/12')
    expect(rangeLabel('2026-12-01', null)).toBe('desde 01/12')
    expect(rangeLabel(null, null)).toBeNull()
  })
})
