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
  created_at: string
  url: string
}

export interface CompanyCreated {
  tenant: Company
  admin_invite_url: string
}

/** O console da Sonand fica em admin.<domínio>; o resto dos subdomínios são empresas. */
export const isConsoleHost = (hostname = window.location.hostname) => hostname.split('.')[0] === 'admin'
