import { DoorOpen, ShieldCheck, Users } from 'lucide-react'
import type { GrantStatus, ResourceKind } from './types'

export const KIND_LABEL: Record<ResourceKind, string> = {
  door: 'Porta (Control iD)',
  m365_group: 'Grupo Microsoft 365',
  m365_license: 'Licença Microsoft 365',
}

export const KIND_ICON = { door: DoorOpen, m365_group: Users, m365_license: ShieldCheck } as const

export const EXTERNAL_ID_LABEL: Record<ResourceKind, string> = {
  door: 'Nº da regra de acesso no equipamento',
  m365_group: 'ID do grupo (Object ID)',
  m365_license: 'ID da licença (SKU ID)',
}

export const STATUS_LABEL: Record<GrantStatus, { label: string; className: string }> = {
  active: { label: 'Ativo', className: 'bg-emerald-50 text-emerald-700 border-emerald-200' },
  revoked: { label: 'Revogado', className: 'bg-muted text-muted-foreground' },
  failed: { label: 'Falhou', className: 'bg-red-50 text-red-700 border-red-200' },
}

export const isPhysical = (k: ResourceKind) => k === 'door'

/** Fim do dia escolhido no fuso de São Paulo (sem horário de verão desde 2019), em ISO. */
export function endOfDaySP(date: string): string {
  return `${date}T23:59:00-03:00`
}
