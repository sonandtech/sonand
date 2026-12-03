import { isConsoleHost, seatsLabel } from './types'

test('console só no subdomínio admin', () => {
  expect(isConsoleHost('admin.sonand.com.br')).toBe(true)
  expect(isConsoleHost('admin.localhost')).toBe(true)
  expect(isConsoleHost('acme.sonand.com.br')).toBe(false)
  expect(isConsoleHost('administracao.sonand.com.br')).toBe(false)
})

test('rótulo de licenças', () => {
  expect(seatsLabel({ max_users: 10, users_used: 3 })).toBe('3 de 10')
  expect(seatsLabel({ max_users: null, users_used: 7 })).toBe('7 · sem limite')
})
