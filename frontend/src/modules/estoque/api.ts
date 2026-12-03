import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '@/lib/api'
import type { User } from '@/lib/types'
import type { InventorySummary, Item, ItemCategory, ItemDetail, Movement, MovementInput } from './types'

export interface ItemFilters {
  q?: string
  category?: ItemCategory
  low_stock?: boolean
  include_inactive?: boolean
}

export const inventoryKeys = {
  all: ['inventory'] as const,
  items: (f: ItemFilters) => ['inventory', 'items', f] as const,
  item: (id: number) => ['inventory', 'item', id] as const,
  summary: ['inventory', 'summary'] as const,
  ticket: (ticketId: number) => ['inventory', 'ticket', ticketId] as const,
}

export const useItems = (f: ItemFilters) =>
  useQuery({
    queryKey: inventoryKeys.items(f),
    queryFn: () => api<Item[]>('/inventory/items', { query: { ...f } }),
    placeholderData: keepPreviousData,
  })

export const useItem = (id: number) =>
  useQuery({ queryKey: inventoryKeys.item(id), queryFn: () => api<ItemDetail>(`/inventory/items/${id}`) })

export const useInventorySummary = () =>
  useQuery({ queryKey: inventoryKeys.summary, queryFn: () => api<InventorySummary>('/inventory/summary') })

export const useTicketMovements = (ticketId: number, enabled: boolean) =>
  useQuery({
    queryKey: inventoryKeys.ticket(ticketId),
    queryFn: () => api<Movement[]>('/inventory/movements', { query: { ticket_id: ticketId } }),
    enabled,
  })

export function useSaveItem(id?: number) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (data: Partial<Item> & { initial_quantity?: number }) =>
      id
        ? api<Item>(`/inventory/items/${id}`, { method: 'PATCH', json: data })
        : api<Item>('/inventory/items', { method: 'POST', json: data }),
    onSuccess: () => qc.invalidateQueries({ queryKey: inventoryKeys.all }),
  })
}

export function useAddMovement(itemId?: number) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ item, ...data }: MovementInput & { item?: number }) =>
      api<Movement>(`/inventory/items/${item ?? itemId}/movements`, { method: 'POST', json: data }),
    onSuccess: (_m, vars) => {
      qc.invalidateQueries({ queryKey: inventoryKeys.all })
      if (vars.ticket_id) qc.invalidateQueries({ queryKey: ['tickets', 'detail', vars.ticket_id] })
    },
  })
}

export const useActiveUsers = (enabled = true) =>
  useQuery({
    queryKey: ['users', 'active'],
    queryFn: () => api<User[]>('/users', { query: { active_only: true } }),
    enabled,
    staleTime: 5 * 60_000,
  })

