import type { UserRef } from '@/lib/types'

export type Category = 'equipment_request' | 'technical_issue' | 'system_access' | 'physical_access' | 'other'
export type Priority = 'low' | 'medium' | 'high'
export type Status = 'open' | 'in_progress' | 'waiting_user' | 'resolved' | 'closed'
export type EventType = 'created' | 'status_changed' | 'assignee_changed' | 'priority_changed' | 'category_changed'

export interface TicketSummary {
  id: number
  number: number
  code: string
  title: string
  category: Category
  priority: Priority
  status: Status
  requester: UserRef
  assignee: UserRef | null
  created_at: string
  updated_at: string
  resolved_at: string | null
  closed_at: string | null
}

export interface Attachment {
  id: number
  message_id: number | null
  filename: string
  content_type: string
  size: number
  internal: boolean
  created_at: string
}

export interface Message {
  id: number
  author: UserRef
  body: string
  internal: boolean
  created_at: string
  attachments: Attachment[]
}

export interface TicketEvent {
  id: number
  actor: UserRef
  type: EventType
  from_value: string | null
  to_value: string | null
  created_at: string
}

export interface TicketDetail extends TicketSummary {
  description: string
  attachments: Attachment[]
  messages: Message[]
  events: TicketEvent[]
  allowed_transitions: Status[]
  can_reopen: boolean
}

export interface TicketPage {
  items: TicketSummary[]
  total: number
  page: number
  page_size: number
}

export interface DashboardCounts {
  open: number
  in_progress: number
  waiting_user: number
  resolved_today: number
}

export interface TicketFilters {
  status?: Status[]
  category?: Category[]
  priority?: Priority[]
  assignee?: string
  q?: string
  page?: number
  page_size?: number
}

export interface TicketUpdate {
  status?: Status
  assignee_id?: number | null
  priority?: Priority
  category?: Category
}
