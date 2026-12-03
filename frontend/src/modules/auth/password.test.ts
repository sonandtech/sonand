import { passwordProblem } from './password'

test('política de senha', () => {
  expect(passwordProblem('curta1')).toMatch(/10 caracteres/)
  expect(passwordProblem('1234567890')).toMatch(/letras/)
  expect(passwordProblem('somenteletras')).toMatch(/letras/)
  expect(passwordProblem('tps-reports-42')).toBeNull()
})
