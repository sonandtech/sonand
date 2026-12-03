import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '@/lib/api'
import type { ApiKey, ApiKeyCreated, ApiKeyInput } from './types'

const KEY = ['api-keys'] as const

export function useApiKeys() {
  return useQuery({ queryKey: KEY, queryFn: () => api<ApiKey[]>('/integrations/keys') })
}

export function useCreateApiKey() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (data: ApiKeyInput) => api<ApiKeyCreated>('/integrations/keys', { method: 'POST', json: data }),
    onSuccess: () => qc.invalidateQueries({ queryKey: KEY }),
  })
}

export function useRevokeApiKey() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (id: number) => api<ApiKey>(`/integrations/keys/${id}`, { method: 'DELETE' }),
    onSuccess: () => qc.invalidateQueries({ queryKey: KEY }),
  })
}
