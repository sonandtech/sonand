import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { Toaster } from '@/components/ui/sonner'
import { ApiError } from '@/lib/api'
import { AuthProvider } from '@/lib/auth'
import { initTheme } from '@/lib/theme'
import { App } from './App'
import { ConsoleApp } from '@/modules/console/ConsoleApp'
import { isConsoleHost } from '@/modules/console/types'
import './index.css'

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 15_000,
      retry: (count, err) => !(err instanceof ApiError && err.status < 500) && count < 2,
    },
  },
})

initTheme()

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      {isConsoleHost() ? (
        <ConsoleApp />
      ) : (
        <AuthProvider>
          <App />
        </AuthProvider>
      )}
      <Toaster />
    </QueryClientProvider>
  </StrictMode>,
)
