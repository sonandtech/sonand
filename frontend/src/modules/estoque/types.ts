import type { UserRef } from '@/lib/types'

export type ItemCategory =
  | 'computer'
  | 'monitor'
  | 'peripheral'
  | 'phone'
  | 'network'
  | 'component'
  | 'consumable'
  | 'other'
export type MovementKind = 'entry' | 'exit' | 'adjustment'

export interface Item {
  id: number
  sku: string
  name: string
  category: ItemCategory
  unit: string
  quantity: number
  min_quantity: number
  location: string | null
  notes: string | null
  is_active: boolean
  low_stock: boolean
  created_at: string
  updated_at: string
}

export interface Movement {
  id: number
  kind: MovementKind
  delta: number
  balance_after: number
  notes: string | null
  item: { id: number; sku: string; name: string; unit: string }
  ticket: { id: number; code: string; title: string } | null
  recipient: UserRef | null
  created_by: UserRef
  created_at: string
}

export interface ItemDetail extends Item {
  movements: Movement[]
}

export interface InventorySummary {
  items: number
  units: number
  low_stock: number
  exits_30d: number
}

export interface MovementInput {
  kind: MovementKind
  quantity: number
  notes?: string
  ticket_id?: number | null
  recipient_id?: number | null
}
