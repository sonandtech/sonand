export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

type TokenGetter = () => Promise<string | null>
let getToken: TokenGetter = async () => null
let onUnauthorized: () => void = () => {}
let onSuspended: () => void = () => {}

export const SUSPENDED_MESSAGE = 'Acesso da empresa suspenso. Fale com a Sonand.'

export function configureApi(opts: {
  getToken: TokenGetter
  onUnauthorized: () => void
  onSuspended?: () => void
}) {
  getToken = opts.getToken
  onUnauthorized = opts.onUnauthorized
  onSuspended = opts.onSuspended ?? (() => {})
}

type Query = Record<string, string | number | boolean | (string | number)[] | null | undefined>

export function buildQuery(params: Query = {}): string {
  const sp = new URLSearchParams()
  for (const [key, value] of Object.entries(params)) {
    if (value === undefined || value === null || value === '') continue
    if (Array.isArray(value)) value.forEach((v) => sp.append(key, String(v)))
    else sp.set(key, String(value))
  }
  const s = sp.toString()
  return s ? `?${s}` : ''
}

function errorMessage(status: number, body: unknown): string {
  const detail = (body as { detail?: unknown })?.detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail) && detail.length) return 'Dados inválidos. Verifique os campos.'
  if (status === 403) return 'Você não tem permissão para esta ação.'
  if (status === 404) return 'Não encontrado.'
  if (status >= 500) return 'Erro no servidor. Tente novamente.'
  return `Erro ${status}`
}

async function raw(
  path: string,
  init: RequestInit & { json?: unknown; query?: Query } = {},
): Promise<Response> {
  const { json, query, headers, ...rest } = init
  const h = new Headers(headers)
  const token = await getToken()
  if (token) h.set('Authorization', `Bearer ${token}`)
  let body = rest.body
  if (json !== undefined) {
    h.set('Content-Type', 'application/json')
    body = JSON.stringify(json)
  }
  const res = await fetch(`/api${path}${buildQuery(query)}`, { ...rest, headers: h, body })
  if (!res.ok) {
    const data = await res.json().catch(() => null)
    const message = errorMessage(res.status, data)
    // 401 em login/convite é "senha errada", não "sessão expirada"
    if (res.status === 401 && token) onUnauthorized()
    if (res.status === 403 && message === SUSPENDED_MESSAGE) onSuspended()
    throw new ApiError(res.status, message)
  }
  return res
}

export async function api<T>(
  path: string,
  init: RequestInit & { json?: unknown; query?: Query } = {},
): Promise<T> {
  const res = await raw(path, init)
  if (res.status === 204) return undefined as T
  return res.json() as Promise<T>
}

export async function apiBlob(path: string): Promise<Blob> {
  return (await raw(path)).blob()
}
