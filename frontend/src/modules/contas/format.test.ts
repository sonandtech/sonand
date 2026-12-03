import { describe, expect, it } from 'vitest'
import { formatCNPJ, formatDay, parseBRL, statusOf, toInputBRL } from './format'

describe('contas: formatação', () => {
  it('lê valores digitados em reais', () => {
    expect(parseBRL('1.234,56')).toBe('1234.56')
    expect(parseBRL('R$ 899,9')).toBe('899.90')
    expect(parseBRL('1500')).toBe('1500.00')
    expect(parseBRL('12.5')).toBe('12.50')
    expect(parseBRL('0')).toBeNull()
    expect(parseBRL('abc')).toBeNull()
    expect(toInputBRL('1234.5')).toBe('1.234,50')
  })
  it('data pura sem deslocar o dia', () => {
    expect(formatDay('2026-12-09')).toBe('09/12/2026')
  })
  it('CNPJ e situação vencida', () => {
    expect(formatCNPJ('12345678000195')).toBe('12.345.678/0001-95')
    expect(statusOf({ status: 'open', overdue: true }).label).toBe('Vencida')
    expect(statusOf({ status: 'to_review', overdue: false }).label).toBe('A conferir')
    expect(statusOf({ status: 'to_review', overdue: true }).label).toBe('Vencida · a conferir')
  })
})
