import type { UserRef } from '@/lib/types'

export type ResourceKind = 'door' | 'm365_group' | 'm365_license'
export type GrantStatus = 'active' | 'revoked' | 'failed'

export interface Resource {
  id: number
  kind: ResourceKind
  name: string
  description: string | null
  external_id: string | null
  device_url: string | null
  device_login: string | null
  has_device_password: boolean
  is_active: boolean
  active_grants: number
}

export interface Grant {
  id: number
  status: GrantStatus
  resource: { id: number; kind: ResourceKind; name: string }
  user: UserRef
  ticket: { id: number; code: string; title: string } | null
  expires_at: string | null
  notes: string | null
  last_error: string | null
  granted_by: UserRef
  granted_at: string | null
  revoked_by: UserRef | null
  revoked_at: string | null
  revoke_reason: string | null
  created_at: string
}

export interface AccessSummary {
  active: number
  doors: number
  systems: number
  attention: number
  expiring_7d: number
  integration: 'simulated' | 'live'
  microsoft_linked: boolean
}

export interface GrantInput {
  resource_id: number
  user_id?: number | null
  ticket_id?: number | null
  expires_at?: string | null
  notes?: string
}

export interface GrantFilters {
  status?: GrantStatus[]
  attention?: boolean
  q?: string
  ticket_id?: number
}
