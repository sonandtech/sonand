import { describe, expect, it } from 'vitest'
import { endOfDaySP } from './labels'

describe('endOfDaySP', () => {
  it('vira o fim do dia em São Paulo', () => {
    expect(new Date(endOfDaySP('2026-12-10')).toISOString()).toBe('2026-12-11T02:59:00.000Z')
  })
})
