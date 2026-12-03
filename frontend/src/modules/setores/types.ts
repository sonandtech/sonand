export interface DepartmentRef {
  id: number
  name: string
}

export interface Department extends DepartmentRef {
  description: string | null
  is_active: boolean
}

/** Visão do admin: membros, setores que este pode ver e chamados em aberto. */
export interface DepartmentAdmin extends Department {
  email: string | null
  member_ids: number[]
  can_view_ids: number[]
  open_tickets: number
}

export interface DepartmentInput {
  name: string
  description: string | null
  email: string | null
  member_ids: number[]
  can_view_ids: number[]
  is_active?: boolean
}
