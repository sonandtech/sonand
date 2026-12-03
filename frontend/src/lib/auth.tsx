import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import type { PublicClientApplication } from '@azure/msal-browser'
import { useQueryClient } from '@tanstack/react-query'
import { api, ApiError, configureApi } from './api'
import type { User } from './types'

/** Dados públicos da empresa do subdomínio atual (GET /api/tenant). */
export interface TenantInfo {
  slug: string
  name: string
  status: 'active' | 'suspended'
  dev_login: boolean
  microsoft: boolean
  ms_client_id: string | null
  ms_api_scope: string | null
}

interface Session {
  access_token: string
  user: User
}

type Status = 'loading' | 'anonymous' | 'authenticated' | 'no-tenant' | 'suspended' | 'error'

interface AuthState {
  status: Status
  tenant: TenantInfo | null
  user: User | null
  error: string | null
  passwordLogin: (email: string, password: string) => Promise<void>
  microsoftLogin: () => Promise<void>
  devLogin: (userId: number) => Promise<void>
  /** Inicia a sessão a partir de uma resposta de login (ex.: aceite de convite). */
  startSession: (s: Session) => void
  logout: () => void
}

const AuthContext = createContext<AuthState | null>(null)
// O localStorage é por origem: cada subdomínio (empresa) tem a sua própria sessão.
const TOKEN_KEY = 'sonand.token'

function readToken(): string | null {
  try {
    return localStorage.getItem(TOKEN_KEY)
  } catch {
    return null
  }
}

function writeToken(token: string | null) {
  try {
    if (token) localStorage.setItem(TOKEN_KEY, token)
    else localStorage.removeItem(TOKEN_KEY)
  } catch {
    /* navegação privada: a sessão dura só esta aba */
  }
}

async function createMsal(tenant: TenantInfo): Promise<PublicClientApplication> {
  // MSAL só é baixado quando a empresa usa login Microsoft
  const { PublicClientApplication } = await import('@azure/msal-browser')
  const client = new PublicClientApplication({
    auth: {
      clientId: tenant.ms_client_id!,
      // app multi-tenant: qualquer diretório corporativo; o backend confere se é o da empresa
      authority: 'https://login.microsoftonline.com/organizations',
      redirectUri: window.location.origin,
    },
    cache: { cacheLocation: 'sessionStorage' },
  })
  await client.initialize()
  return client
}

const msScopes = (t: TenantInfo) => [t.ms_api_scope || `${t.ms_client_id}/.default`]

export function AuthProvider({ children }: { children: ReactNode }) {
  const qc = useQueryClient()
  const [tenant, setTenant] = useState<TenantInfo | null>(null)
  const [user, setUser] = useState<User | null>(null)
  const [status, setStatus] = useState<Status>('loading')
  const [error, setError] = useState<string | null>(null)
  const token = useRef<string | null>(readToken())
  const msal = useRef<PublicClientApplication | null>(null)

  const clearSession = useCallback(() => {
    token.current = null
    writeToken(null)
    setUser(null)
    setStatus((s) => (s === 'suspended' ? s : 'anonymous'))
    qc.clear()
  }, [qc])

  const startSession = useCallback(
    (s: Session) => {
      token.current = s.access_token
      writeToken(s.access_token)
      qc.clear()
      setUser(s.user)
      setError(null)
      setStatus('authenticated')
    },
    [qc],
  )

  const onForbidden = useCallback(() => setStatus('suspended'), [])

  useEffect(() => {
    configureApi({ getToken: async () => token.current, onUnauthorized: clearSession, onSuspended: onForbidden })
  }, [clearSession, onForbidden])

  useEffect(() => {
    let cancelled = false
    const boot = async () => {
      let info: TenantInfo
      try {
        info = await api<TenantInfo>('/tenant')
      } catch (e) {
        if (cancelled) return
        if (e instanceof ApiError && e.status === 404) setStatus('no-tenant')
        else {
          setStatus('error')
          setError('Não foi possível conectar à API.')
        }
        return
      }
      if (cancelled) return
      setTenant(info)
      if (info.status === 'suspended') {
        setStatus('suspended')
        return
      }
      // Volta de um login Microsoft por redirecionamento: troca o token da Microsoft pela sessão
      if (info.microsoft) {
        try {
          const client = await createMsal(info)
          msal.current = client
          const result = await client.handleRedirectPromise()
          if (result?.accessToken) {
            const s = await api<Session>('/auth/microsoft', {
              method: 'POST',
              json: { access_token: result.accessToken },
            })
            if (!cancelled) startSession(s)
            return
          }
        } catch (e) {
          if (!cancelled) setError((e as Error).message)
        }
      }
      if (!token.current) {
        if (!cancelled) setStatus('anonymous')
        return
      }
      try {
        const me = await api<User>('/auth/me')
        if (!cancelled) {
          setUser(me)
          setStatus('authenticated')
        }
      } catch {
        if (!cancelled) clearSession()
      }
    }
    boot()
    return () => {
      cancelled = true
    }
  }, [clearSession, startSession])

  const passwordLogin = useCallback(
    async (email: string, password: string) => {
      startSession(await api<Session>('/auth/login', { method: 'POST', json: { email, password } }))
    },
    [startSession],
  )

  const devLogin = useCallback(
    async (userId: number) => {
      startSession(await api<Session>('/auth/dev-login', { method: 'POST', json: { user_id: userId } }))
    },
    [startSession],
  )

  const microsoftLogin = useCallback(async () => {
    if (!tenant?.microsoft) return
    msal.current ??= await createMsal(tenant)
    await msal.current.loginRedirect({ scopes: msScopes(tenant), prompt: 'select_account' })
  }, [tenant])

  const value = useMemo<AuthState>(
    () => ({ status, tenant, user, error, passwordLogin, microsoftLogin, devLogin, startSession, logout: clearSession }),
    [status, tenant, user, error, passwordLogin, microsoftLogin, devLogin, startSession, clearSession],
  )
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

// eslint-disable-next-line react-refresh/only-export-components
export function useAuth(): AuthState {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth fora do AuthProvider')
  return ctx
}

// eslint-disable-next-line react-refresh/only-export-components
export function useCurrentUser(): User {
  const { user } = useAuth()
  if (!user) throw new Error('usuário não autenticado')
  return user
}
