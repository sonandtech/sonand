import { isConsoleHost } from './types'

test('console só no subdomínio admin', () => {
  expect(isConsoleHost('admin.sonand.com.br')).toBe(true)
  expect(isConsoleHost('admin.localhost')).toBe(true)
  expect(isConsoleHost('acme.sonand.com.br')).toBe(false)
  expect(isConsoleHost('administracao.sonand.com.br')).toBe(false)
})
