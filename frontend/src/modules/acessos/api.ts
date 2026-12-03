import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '@/lib/api'
import type { AccessSummary, Grant, GrantFilters, GrantInput, Resource } from './types'

const keys = {
  all: ['access'] as const,
  grants: (f: GrantFilters) => ['access', 'grants', f] as const,
  resources: (inactive: boolean) => ['access', 'resources', inactive] as const,
  summary: ['access', 'summary'] as const,
  me: ['access', 'me'] as const,
}

export const useGrants = (f: GrantFilters, enabled = true) =>
  useQuery({
    queryKey: keys.grants(f),
    queryFn: () => api<Grant[]>('/access/grants', { query: { ...f } }),
    placeholderData: keepPreviousData,
    enabled,
  })

export const useResources = (includeInactive = false) =>
  useQuery({
    queryKey: keys.resources(includeInactive),
    queryFn: () => api<Resource[]>('/access/resources', { query: { include_inactive: includeInactive } }),
  })

export const useAccessSummary = () =>
  useQuery({ queryKey: keys.summary, queryFn: () => api<AccessSummary>('/access/summary') })

export const useMyAccess = () => useQuery({ queryKey: keys.me, queryFn: () => api<Grant[]>('/access/me') })

function useInvalidate() {
  const qc = useQueryClient()
  return (ticketId?: number | null) => {
    qc.invalidateQueries({ queryKey: keys.all })
    if (ticketId) qc.invalidateQueries({ queryKey: ['tickets', 'detail', ticketId] })
  }
}

export function useCreateGrant() {
  const done = useInvalidate()
  return useMutation({
    mutationFn: (data: GrantInput) => api<Grant>('/access/grants', { method: 'POST', json: data }),
    onSuccess: (g) => done(g.ticket?.id),
  })
}

export function useGrantAction() {
  const done = useInvalidate()
  return useMutation({
    mutationFn: ({ id, action, reason }: { id: number; action: 'revoke' | 'retry'; reason?: string }) =>
      api<Grant>(`/access/grants/${id}/${action}`, { method: 'POST', json: action === 'revoke' ? { reason } : undefined }),
    onSettled: (g) => done(g?.ticket?.id),
  })
}

export function useSaveResource(id?: number) {
  const done = useInvalidate()
  return useMutation({
    mutationFn: ({ id: target = id, ...data }: Partial<Resource> & { device_password?: string }) =>
      target
        ? api<Resource>(`/access/resources/${target}`, { method: 'PATCH', json: data })
        : api<Resource>('/access/resources', { method: 'POST', json: data }),
    onSuccess: () => done(),
  })
}
