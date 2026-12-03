import type { UserRef } from '@/lib/types'

export type BillStatus = 'to_review' | 'open' | 'paid' | 'canceled'
export type BillSource = 'email' | 'upload' | 'manual'

export interface Bill {
  id: number
  status: BillStatus
  source: BillSource
  supplier_name: string | null
  supplier_document: string | null
  description: string | null
  amount: string | null
  due_date: string | null
  barcode: string | null
  barcode_formatted: string | null
  warnings: string[]
  notes: string | null
  overdue: boolean
  paid_at: string | null
  paid_amount: string | null
  paid_by: UserRef | null
  email_from: string | null
  email_subject: string | null
  received_at: string | null
  file_name: string | null
  file_size: number | null
  created_by: UserRef | null
  created_at: string
  updated_at: string
}

export interface Bucket {
  count: number
  total: string
}

export interface PayablesSummary {
  to_review: number
  open: Bucket
  overdue: Bucket
  due_7d: Bucket
  paid_month: Bucket
}

export interface PayablesSettings {
  mailbox: string | null
  enabled: boolean
  last_sync_at: string | null
  last_sync_error: string | null
  last_sync_imported: number
  integration: 'simulated' | 'live'
  microsoft_linked: boolean
}

export interface BillInput {
  supplier_name?: string | null
  supplier_document?: string | null
  description?: string | null
  amount?: string | null
  due_date?: string | null
  barcode?: string | null
  notes?: string | null
  status?: BillStatus
  paid_at?: string | null
  paid_amount?: string | null
}

export interface BillFilters {
  status?: BillStatus[]
  overdue?: boolean
  q?: string
}
