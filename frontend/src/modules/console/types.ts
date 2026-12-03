export interface PlatformUser {
  id: number
  email: string
  name: string
}

export interface Company {
  id: number
  slug: string
  name: string
  ticket_prefix: string
  status: 'active' | 'suspended'
  entra_tenant_id: string | null
  /** usuários contratados além de 1 admin incluso; null = sem limite */
  max_users: number | null
  /** vagas ocupadas (ativos + convites pendentes, sem o admin incluso) */
  users_used: number
  tickets_open: number
  tickets_30d: number
  created_at: string
  url: string
}

export function seatsLabel(c: Pick<Company, 'max_users' | 'users_used'>): string {
  return c.max_users === null ? `${c.users_used} · sem limite` : `${c.users_used} de ${c.max_users}`
}

export interface CompanyCreated {
  tenant: Company
  admin_invite_url: string
  emailed: boolean
}

/** O console da Sonand fica em admin.<domínio>; o resto dos subdomínios são empresas. */
export const isConsoleHost = (hostname = window.location.hostname) => hostname.split('.')[0] === 'admin'
