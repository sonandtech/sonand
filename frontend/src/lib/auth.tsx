import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import type { AccountInfo, PublicClientApplication } from '@azure/msal-browser'
import { useQueryClient } from '@tanstack/react-query'
import { api, configureApi } from './api'
import type { User } from './types'

interface AuthConfig {
  mode: 'dev' | 'oidc'
  tenant_id?: string
  client_id?: string
  api_scope?: string
}

interface AuthState {
  status: 'loading' | 'anonymous' | 'authenticated' | 'error'
  mode: AuthConfig['mode'] | null
  user: User | null
  error: string | null
  devLogin: (userId: number) => Promise<void>
  oidcLogin: () => Promise<void>
  logout: () => void
}

const AuthContext = createContext<AuthState | null>(null)
const DEV_TOKEN_KEY = 'sonand.devToken'

export function AuthProvider({ children }: { children: ReactNode }) {
  const qc = useQueryClient()
  const [config, setConfig] = useState<AuthConfig | null>(null)
  const [user, setUser] = useState<User | null>(null)
  const [status, setStatus] = useState<AuthState['status']>('loading')
  const [error, setError] = useState<string | null>(null)
  const msal = useRef<PublicClientApplication | null>(null)
  const account = useRef<AccountInfo | null>(null)

  const clearSession = useCallback(() => {
    localStorage.removeItem(DEV_TOKEN_KEY)
    setUser(null)
    setStatus('anonymous')
    qc.clear()
  }, [qc])

  const getToken = useCallback(async (): Promise<string | null> => {
    if (!config) return null
    if (config.mode === 'dev') return localStorage.getItem(DEV_TOKEN_KEY)
    const client = msal.current
    if (!client || !account.current) return null
    const scopes = [config.api_scope || `${config.client_id}/.default`]
    try {
      const r = await client.acquireTokenSilent({ scopes, account: account.current })
      return r.accessToken
    } catch (e) {
      if ((e as Error).name === 'InteractionRequiredAuthError') await client.acquireTokenRedirect({ scopes })
      throw e
    }
  }, [config])

  useEffect(() => {
    configureApi({ getToken, onUnauthorized: clearSession })
  }, [getToken, clearSession])

  // 1) carrega configuração de auth do backend
  useEffect(() => {
    api<AuthConfig>('/auth/config')
      .then((cfg) => {
        setConfig(cfg)
        if (cfg.mode === 'dev' && !localStorage.getItem(DEV_TOKEN_KEY)) setStatus('anonymous')
      })
      .catch(() => {
        setStatus('error')
        setError('Não foi possível conectar à API.')
      })
  }, [])

  // 2) restaura sessão
  useEffect(() => {
    if (!config) return
    let cancelled = false
    const loadMe = async () => {
      try {
        const me = await api<User>('/auth/me')
        if (!cancelled) {
          setUser(me)
          setStatus('authenticated')
        }
      } catch (e) {
        if (!cancelled) {
          setStatus('anonymous')
          if (config.mode === 'oidc') setError((e as Error).message)
        }
      }
    }
    if (config.mode === 'dev') {
      if (localStorage.getItem(DEV_TOKEN_KEY)) loadMe()
      return
    }
    let client: PublicClientApplication
    // MSAL só é baixado quando o modo OIDC está ativo
    import('@azure/msal-browser')
      .then(({ PublicClientApplication }) => {
        client = new PublicClientApplication({
          auth: {
            clientId: config.client_id!,
            authority: `https://login.microsoftonline.com/${config.tenant_id}`,
            redirectUri: window.location.origin,
          },
          cache: { cacheLocation: 'sessionStorage' },
        })
        msal.current = client
        return client.initialize()
      })
      .then(() => client.handleRedirectPromise())
      .then((result) => {
        const acc = result?.account ?? client.getAllAccounts()[0] ?? null
        account.current = acc
        if (acc) {
          client.setActiveAccount(acc)
          return loadMe()
        }
        if (!cancelled) setStatus('anonymous')
      })
      .catch((e) => {
        if (!cancelled) {
          setStatus('error')
          setError(String(e?.message ?? e))
        }
      })
    return () => {
      cancelled = true
    }
  }, [config])

  const devLogin = useCallback(async (userId: number) => {
    const r = await api<{ access_token: string; user: User }>('/auth/dev-login', {
      method: 'POST',
      json: { user_id: userId },
    })
    localStorage.setItem(DEV_TOKEN_KEY, r.access_token)
    qc.clear()
    setUser(r.user)
    setStatus('authenticated')
  }, [qc])

  const oidcLogin = useCallback(async () => {
    if (!msal.current || !config) return
    await msal.current.loginRedirect({ scopes: [config.api_scope || `${config.client_id}/.default`] })
  }, [config])

  const logout = useCallback(() => {
    if (config?.mode === 'oidc' && msal.current) {
      msal.current.logoutRedirect({ postLogoutRedirectUri: window.location.origin })
      return
    }
    clearSession()
  }, [config, clearSession])

  const value = useMemo<AuthState>(
    () => ({ status, mode: config?.mode ?? null, user, error, devLogin, oidcLogin, logout }),
    [status, config, user, error, devLogin, oidcLogin, logout],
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
