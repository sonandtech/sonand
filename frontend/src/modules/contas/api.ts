import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '@/lib/api'
import type { Bill, BillFilters, BillInput, PayablesSettings, PayablesSummary } from './types'

const keys = {
  all: ['payables'] as const,
  bills: (f: BillFilters) => ['payables', 'bills', f] as const,
  bill: (id: number) => ['payables', 'bill', id] as const,
  summary: ['payables', 'summary'] as const,
  settings: ['payables', 'settings'] as const,
}

export const useBills = (f: BillFilters) =>
  useQuery({
    queryKey: keys.bills(f),
    queryFn: () => api<Bill[]>('/payables/bills', { query: { ...f } }),
    placeholderData: keepPreviousData,
  })

export const useBill = (id: number) => useQuery({ queryKey: keys.bill(id), queryFn: () => api<Bill>(`/payables/bills/${id}`) })

export const usePayablesSummary = () =>
  useQuery({ queryKey: keys.summary, queryFn: () => api<PayablesSummary>('/payables/summary') })

export const usePayablesSettings = () =>
  useQuery({ queryKey: keys.settings, queryFn: () => api<PayablesSettings>('/payables/settings') })

function useDone() {
  const qc = useQueryClient()
  return () => qc.invalidateQueries({ queryKey: keys.all })
}

export function useSaveBill(id?: number) {
  const done = useDone()
  return useMutation({
    mutationFn: (data: BillInput) =>
      id
        ? api<Bill>(`/payables/bills/${id}`, { method: 'PATCH', json: data })
        : api<Bill>('/payables/bills', { method: 'POST', json: data }),
    onSuccess: done,
  })
}

export function useImportBill() {
  const done = useDone()
  return useMutation({
    mutationFn: (file: File) => {
      const fd = new FormData()
      fd.append('file', file)
      return api<Bill>('/payables/bills/import', { method: 'POST', body: fd })
    },
    onSuccess: done,
  })
}

export function useSync() {
  const done = useDone()
  return useMutation({
    mutationFn: () => api<{ imported: number; skipped: number; error: string | null }>('/payables/sync', { method: 'POST' }),
    onSuccess: done,
  })
}

export function useSaveSettings() {
  const done = useDone()
  return useMutation({
    mutationFn: (data: { mailbox: string | null; enabled: boolean }) =>
      api<PayablesSettings>('/payables/settings', { method: 'PUT', json: data }),
    onSuccess: done,
  })
}

export interface PayablesAccess {
  user_ids: number[]
  department_ids: number[]
}

/** Quem, além dos admins, abre Contas a Pagar (só o admin consulta e altera). */
export const usePayablesAccess = () =>
  useQuery({ queryKey: ['payables', 'access'], queryFn: () => api<PayablesAccess>('/payables/access') })

export function useSavePayablesAccess() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (data: PayablesAccess) => api<PayablesAccess>('/payables/access', { method: 'PUT', json: data }),
    onSuccess: (data) => qc.setQueryData(['payables', 'access'], data),
  })
}
