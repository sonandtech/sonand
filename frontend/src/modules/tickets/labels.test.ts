import { validateFiles } from './fileValidation'
import { describeEvent } from './labels'

describe('describeEvent', () => {
  it('descreve eventos de auditoria em português', () => {
    expect(describeEvent('status_changed', 'open', 'in_progress')).toBe('alterou o status de Aberto para Em andamento')
    expect(describeEvent('status_changed', 'resolved', 'open')).toBe('reabriu o chamado')
    expect(describeEvent('assignee_changed', null, 'Carla')).toBe('atribuiu a Carla')
    expect(describeEvent('assignee_changed', 'Carla', 'Diego')).toBe('transferiu de Carla para Diego')
    expect(describeEvent('assignee_changed', 'Carla', null)).toBe('removeu Carla como responsável')
    expect(describeEvent('assignee_changed', null, 'Carla', 'Carla')).toBe('assumiu o chamado')
    expect(describeEvent('priority_changed', 'low', 'high')).toBe('alterou a prioridade de Baixa para Alta')
    expect(describeEvent('department_changed', 'TI', 'RH')).toBe('transferiu do setor TI para RH')
  })
})

describe('validateFiles', () => {
  it('aceita imagens e PDF até 10 MB', () => {
    const ok = new File(['x'], 'print.png', { type: 'image/png' })
    const zip = new File(['x'], 'a.zip', { type: 'application/zip' })
    const big = new File([new Uint8Array(10 * 1024 * 1024 + 1)], 'grande.pdf', { type: 'application/pdf' })
    const r = validateFiles([ok, zip, big])
    expect(r.ok).toEqual([ok])
    expect(r.errors).toEqual(['a.zip: apenas imagens e PDF', 'grande.pdf: maior que 10 MB'])
  })
})
