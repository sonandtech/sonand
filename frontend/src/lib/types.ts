export type Role = 'funcionario' | 'ti' | 'admin'

export interface UserRef {
  id: number
  name: string
  email: string
}

export interface User extends UserRef {
  role: Role
  is_active: boolean
  status: 'active' | 'invited' | 'inactive'
  has_password: boolean
  microsoft: boolean
  created_at: string
  /** Só em /auth/me: pode abrir Contas a Pagar (admin ou liberado pelo admin). */
  can_payables?: boolean
}

/** Resposta de criação/reenvio de convite. */
export interface Invite {
  user: User
  invite_url: string
  expires_at: string
  emailed: boolean
}

export const ROLE_LABEL: Record<Role, string> = {
  funcionario: 'Funcionário',
  ti: 'Equipe (atende setores)',
  admin: 'Administrador',
}

export const isStaff = (u: Pick<User, 'role'> | null | undefined) => u?.role === 'ti' || u?.role === 'admin'
