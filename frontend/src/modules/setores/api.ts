import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '@/lib/api'
import type { Department, DepartmentAdmin, DepartmentInput } from './types'

export const departmentKeys = {
  active: ['departments', 'active'] as const,
  admin: ['departments', 'admin'] as const,
}

/** Setores ativos (para escolher o destino de um chamado). */
export function useDepartments() {
  return useQuery({
    queryKey: departmentKeys.active,
    queryFn: () => api<Department[]>('/departments'),
    staleTime: 5 * 60_000,
  })
}

export function useDepartmentsAdmin(enabled = true) {
  return useQuery({ queryKey: departmentKeys.admin, queryFn: () => api<DepartmentAdmin[]>('/departments/admin'), enabled })
}

export function useSaveDepartment() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ id, ...data }: Partial<DepartmentInput> & { id?: number }) =>
      id
        ? api<DepartmentAdmin>(`/departments/${id}`, { method: 'PATCH', json: data })
        : api<DepartmentAdmin>('/departments', { method: 'POST', json: data }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['departments'] })
      // quem vê o quê mudou: listas e contadores de chamados também
      qc.invalidateQueries({ queryKey: ['tickets'] })
    },
  })
}
