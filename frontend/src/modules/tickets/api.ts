import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '@/lib/api'
import type { User } from '@/lib/types'
import type {
  Category,
  DashboardCounts,
  InboundEmail,
  MailSettings,
  MailSyncResult,
  Message,
  MetricsOut,
  SlaConfig,
  Priority,
  TicketDetail,
  TicketFilters,
  TicketPage,
  TicketUpdate,
} from './types'

export const ticketKeys = {
  all: ['tickets'] as const,
  list: (f: TicketFilters) => ['tickets', 'list', f] as const,
  detail: (id: number) => ['tickets', 'detail', id] as const,
  dashboard: ['tickets', 'dashboard'] as const,
}

export function useTickets(filters: TicketFilters) {
  return useQuery({
    queryKey: ticketKeys.list(filters),
    queryFn: () => api<TicketPage>('/tickets', { query: { ...filters } }),
    placeholderData: keepPreviousData,
  })
}

export function useTicket(id: number) {
  return useQuery({
    queryKey: ticketKeys.detail(id),
    queryFn: () => api<TicketDetail>(`/tickets/${id}`),
  })
}

export function useDashboard(enabled: boolean) {
  return useQuery({
    queryKey: ticketKeys.dashboard,
    queryFn: () => api<DashboardCounts>('/tickets/dashboard'),
    enabled,
    refetchInterval: 60_000,
  })
}

export function useStaffUsers(enabled: boolean) {
  return useQuery({
    queryKey: ['users', 'staff'],
    queryFn: () => api<User[]>('/users', { query: { role: ['ti', 'admin'], active_only: true } }),
    enabled,
    staleTime: 5 * 60_000,
  })
}

function toForm(fields: Record<string, string | boolean>, files: File[]): FormData {
  const fd = new FormData()
  for (const [k, v] of Object.entries(fields)) fd.append(k, String(v))
  files.forEach((f) => fd.append('files', f))
  return fd
}

export interface NewTicket {
  title: string
  description: string
  category: Category
  priority: Priority
  department_id?: number
  files: File[]
}

export function useCreateTicket() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ files, department_id, ...fields }: NewTicket) =>
      api<TicketDetail>('/tickets', {
        method: 'POST',
        body: toForm(department_id ? { ...fields, department_id: String(department_id) } : { ...fields }, files),
      }),
    onSuccess: (t) => {
      qc.setQueryData(ticketKeys.detail(t.id), t)
      qc.invalidateQueries({ queryKey: ticketKeys.all })
    },
  })
}

function useTicketMutation<V>(id: number, fn: (v: V) => Promise<TicketDetail>) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: fn,
    onSuccess: (t) => {
      qc.setQueryData(ticketKeys.detail(id), t)
      qc.invalidateQueries({ queryKey: ['tickets', 'list'] })
      qc.invalidateQueries({ queryKey: ticketKeys.dashboard })
    },
  })
}

export function useUpdateTicket(id: number) {
  return useTicketMutation(id, (data: TicketUpdate) =>
    api<TicketDetail>(`/tickets/${id}`, { method: 'PATCH', json: data }),
  )
}

export function useReopenTicket(id: number) {
  return useTicketMutation(id, () => api<TicketDetail>(`/tickets/${id}/reopen`, { method: 'POST' }))
}

export function useAddMessage(id: number) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ body, internal, files }: { body: string; internal: boolean; files: File[] }) =>
      api<Message>(`/tickets/${id}/messages`, { method: 'POST', body: toForm({ body, internal }, files) }),
    // sem `return`: não segura o onSuccess do componente (que limpa o formulário) até o refetch
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ticketKeys.all })
    },
  })
}

export function useSlaConfig() {
  return useQuery({ queryKey: ['sla-config'], queryFn: () => api<SlaConfig>('/tickets/sla/config') })
}

export function useSaveSlaConfig() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (cfg: SlaConfig) => api<SlaConfig>('/tickets/sla/config', { method: 'PUT', json: cfg }),
    onSuccess: (cfg) => qc.setQueryData(['sla-config'], cfg),
  })
}

export function useMetrics(dateFrom: string, dateTo: string) {
  return useQuery({
    queryKey: ['tickets', 'metrics', dateFrom, dateTo],
    queryFn: () => api<MetricsOut>('/tickets/metrics', { query: { date_from: dateFrom, date_to: dateTo } }),
    placeholderData: keepPreviousData,
  })
}

// ---------------------------------------------------------------- chamados por e-mail (admin)

export const useMailSettings = () =>
  useQuery({ queryKey: ['tickets', 'email', 'settings'], queryFn: () => api<MailSettings>('/tickets/email/settings') })

export const useMailLog = () =>
  useQuery({ queryKey: ['tickets', 'email', 'log'], queryFn: () => api<InboundEmail[]>('/tickets/email/log') })

export function useSaveMailSettings() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (data: { mailbox: string | null; enabled: boolean; default_department_id: number | null }) =>
      api<MailSettings>('/tickets/email/settings', { method: 'PUT', json: data }),
    onSuccess: (s) => qc.setQueryData(['tickets', 'email', 'settings'], s),
  })
}

export function useMailSync() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: () => api<MailSyncResult>('/tickets/email/sync', { method: 'POST' }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ticketKeys.all }),
  })
}
