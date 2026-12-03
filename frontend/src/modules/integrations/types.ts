import type { UserRef } from '@/lib/types'

export type KeyScope = 'read' | 'write'

export interface ApiKey {
  id: number
  name: string
  prefix: string
  scope: KeyScope
  created_by: UserRef
  created_at: string
  expires_at: string | null
  last_used_at: string | null
  revoked_at: string | null
}

export interface ApiKeyCreated extends ApiKey {
  key: string
}

export interface ApiKeyInput {
  name: string
  scope: KeyScope
  expires_in_days: number | null
}
