import { formatBytes, formatMinutes, formatDateTime, formatRelative, initials } from './format'

describe('format', () => {
  it('exibe datas em America/Sao_Paulo', () => {
    // 03:00 UTC = 00:00 em São Paulo (UTC-3)
    expect(formatDateTime('2026-03-10T03:00:00Z')).toBe('10/03/2026, 00:00')
    expect(formatDateTime(null)).toBe('—')
  })

  it('formata tempo relativo em pt-BR', () => {
    const now = new Date('2026-03-10T12:00:00Z')
    expect(formatRelative('2026-03-10T11:59:30Z', now)).toBe('agora')
    expect(formatRelative('2026-03-10T11:45:00Z', now)).toBe('há 15 minutos')
    expect(formatRelative('2026-03-10T09:00:00Z', now)).toBe('há 3 horas')
    expect(formatRelative('2026-03-09T12:00:00Z', now)).toBe('ontem')
  })

  it('formata bytes e iniciais', () => {
    expect(formatBytes(512)).toBe('512 B')
    expect(formatBytes(2048)).toBe('2 KB')
    expect(formatBytes(3.5 * 1024 * 1024)).toBe('3,5 MB')
    expect(initials('Ana Paula Souza')).toBe('AS')
    expect(initials('Carla')).toBe('C')
  })
})

describe('formatMinutes', () => {
  it('mostra minutos úteis em horas', () => {
    expect(formatMinutes(null)).toBe('—')
    expect(formatMinutes(45)).toBe('45 min')
    expect(formatMinutes(120)).toBe('2h')
    expect(formatMinutes(150.4)).toBe('2h 30min')
    expect(formatMinutes(1560)).toBe('26h')
  })
})
