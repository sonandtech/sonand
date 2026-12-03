import type { UserRef } from '@/lib/types'
import type { DepartmentRef } from '@/modules/setores/types'

export type Category = 'equipment_request' | 'technical_issue' | 'system_access' | 'physical_access' | 'other'
export type Priority = 'low' | 'medium' | 'high'
export type Status = 'open' | 'in_progress' | 'waiting_user' | 'resolved' | 'closed'
export type EventType =
  | 'created'
  | 'status_changed'
  | 'assignee_changed'
  | 'priority_changed'
  | 'category_changed'
  | 'department_changed'

export type Source = 'web' | 'email' | 'api'

export type SlaState = 'none' | 'ok' | 'due_soon' | 'breached' | 'paused' | 'met'

export interface SlaInfo {
  state: SlaState
  due_at: string | null
  target: 'first_response' | 'resolution' | null
}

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
  department: DepartmentRef
  /** por onde chegou: tela, e-mail ou integração (API) */
  source: Source
  created_at: string
  updated_at: string
  resolved_at: string | null
  closed_at: string | null
  sla: SlaInfo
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
  /** Equipe que atende o setor do chamado: notas internas, status, responsável, transferência. */
  can_manage: boolean
  /** Quem pode ser responsável (vazio quando não pode gerenciar). */
  assignable: UserRef[]
  first_response_due_at: string | null
  resolution_due_at: string | null
  first_response_at: string | null
  sla_paused_at: string | null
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
  sla_breached: number
  sla_due_soon: number
}

export interface TicketFilters {
  status?: Status[]
  category?: Category[]
  priority?: Priority[]
  department?: number[]
  assignee?: string
  q?: string
  sla?: 'breached' | 'due_soon'
  order?: 'updated' | 'sla'
  created_from?: string
  created_to?: string
  page?: number
  page_size?: number
}

export interface TicketUpdate {
  status?: Status
  assignee_id?: number | null
  department_id?: number
  priority?: Priority
  category?: Category
}

export interface SlaPolicy {
  priority: Priority
  first_response_minutes: number
  resolution_minutes: number
}

export interface SlaConfig {
  policies: SlaPolicy[]
  business_start: string
  business_end: string
  workdays: number[]
  holidays: string[]
  always_on: boolean
}

export interface OperatorMetrics {
  user: UserRef | null
  first_responses: number
  avg_first_response_minutes: number | null
  first_response_sla_pct: number | null
  resolved: number
  avg_resolution_minutes: number | null
  resolution_sla_pct: number | null
  reopened: number
  open_assigned: number
  open_breached: number
}

export interface MetricsOut {
  date_from: string
  date_to: string
  team: OperatorMetrics
  operators: OperatorMetrics[]
}

// ---------------------------------------------------------------- chamados por e-mail

export interface MailSettings {
  mailbox: string | null
  enabled: boolean
  default_department_id: number | null
  last_sync_at: string | null
  last_sync_error: string | null
  integration: 'simulated' | 'live'
  microsoft_linked: boolean
}

export interface MailSyncResult {
  created: number
  replied: number
  ignored: number
  error: string | null
}

export interface InboundEmail {
  id: number
  received_at: string
  from_email: string | null
  subject: string | null
  outcome: 'created' | 'replied' | 'ignored'
  detail: string | null
  ticket: { id: number; code: string } | null
}
