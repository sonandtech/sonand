import type { ReactNode } from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { Loader2 } from 'lucide-react'
import { AppLayout } from '@/components/layout/AppLayout'
import { useAuth } from '@/lib/auth'
import { UsersPage } from '@/modules/admin/UsersPage'
import { LoginPage } from '@/modules/auth/LoginPage'
import { ComingSoonPage } from '@/modules/placeholder/ComingSoonPage'
import { NewTicketPage } from '@/modules/tickets/pages/NewTicketPage'
import { TicketDetailPage } from '@/modules/tickets/pages/TicketDetailPage'
import { TicketsListPage } from '@/modules/tickets/pages/TicketsListPage'

function AdminOnly({ children }: { children: ReactNode }) {
  const { user } = useAuth()
  return user?.role === 'admin' ? children : <Navigate to="/tickets" replace />
}

export function App() {
  const { status, error } = useAuth()

  if (status === 'loading') {
    return (
      <div className="flex min-h-svh items-center justify-center">
        <Loader2 className="size-6 animate-spin text-primary" />
      </div>
    )
  }
  if (status === 'error') {
    return <div className="flex min-h-svh items-center justify-center p-6 text-center text-sm text-destructive">{error}</div>
  }
  if (status === 'anonymous') return <LoginPage />

  return (
    <BrowserRouter>
      <Routes>
        <Route element={<AppLayout />}>
          <Route index element={<Navigate to="/tickets" replace />} />
          <Route path="tickets" element={<TicketsListPage />} />
          <Route path="tickets/novo" element={<NewTicketPage />} />
          <Route path="tickets/:id" element={<TicketDetailPage />} />
          <Route
            path="estoque"
            element={<ComingSoonPage title="Estoque" description="Controle de itens, quantidades e movimentações, integrado aos pedidos de equipamento." />}
          />
          <Route
            path="acessos"
            element={<ComingSoonPage title="Acessos" description="Gestão de acessos físicos (Control iD) e de sistemas (Microsoft 365)." />}
          />
          <Route
            path="contas"
            element={<ComingSoonPage title="Contas a Pagar" description="Leitura automática de boletos e faturas recebidos por e-mail, com controle de vencimentos." />}
          />
          <Route
            path="admin/usuarios"
            element={
              <AdminOnly>
                <UsersPage />
              </AdminOnly>
            }
          />
          <Route path="*" element={<Navigate to="/tickets" replace />} />
        </Route>
      </Routes>
    </BrowserRouter>
  )
}
