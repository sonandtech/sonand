import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '@/lib/api'
import type { Dashboard, Period, TicketStats, Widget } from './types'

const keys = {
  all: ['dashboards'] as const,
  stats: (days: Period) => ['tickets', 'stats', days] as const,
}

export const useDashboards = () => useQuery({ queryKey: keys.all, queryFn: () => api<Dashboard[]>('/dashboards') })

export const useTicketStats = (days: Period) =>
  useQuery({
    queryKey: keys.stats(days),
    queryFn: () => api<TicketStats>('/tickets/stats', { query: { days } }),
    placeholderData: keepPreviousData,
    refetchInterval: 120_000,
  })

export function useCreateDashboard() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (data: { name: string; widgets: Widget[] }) => api<Dashboard>('/dashboards', { method: 'POST', json: data }),
    onSuccess: () => qc.invalidateQueries({ queryKey: keys.all }),
  })
}

export function useUpdateDashboard() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ id, ...data }: { id: number; name?: string; widgets?: Widget[]; position?: number }) =>
      api<Dashboard>(`/dashboards/${id}`, { method: 'PATCH', json: data }),
    // mostra a mudança na hora; se a API recusar, a lista volta ao que está salvo
    onMutate: async ({ id, ...data }) => {
      await qc.cancelQueries({ queryKey: keys.all })
      qc.setQueryData<Dashboard[]>(keys.all, (old) => old?.map((d) => (d.id === id ? { ...d, ...data } : d)))
    },
    onSettled: () => qc.invalidateQueries({ queryKey: keys.all }),
  })
}

export function useDeleteDashboard() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (id: number) => api<void>(`/dashboards/${id}`, { method: 'DELETE' }),
    onSuccess: () => qc.invalidateQueries({ queryKey: keys.all }),
  })
}
