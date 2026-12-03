import type { ReactNode } from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { Loader2 } from 'lucide-react'
import { AppLayout } from '@/components/layout/AppLayout'
import { useAuth } from '@/lib/auth'
import { isStaff } from '@/lib/types'
import { SlaSettingsPage } from '@/modules/admin/SlaSettingsPage'
import { AccountPage } from '@/modules/auth/AccountPage'
import { UsersPage } from '@/modules/admin/UsersPage'
import { AcceptInvitePage } from '@/modules/auth/AcceptInvitePage'
import { LoginPage } from '@/modules/auth/LoginPage'
import { NoTenantScreen, SuspendedScreen } from '@/modules/auth/StatusScreens'
import { InventoryItemPage } from '@/modules/estoque/InventoryItemPage'
import { InventoryListPage } from '@/modules/estoque/InventoryListPage'
import { ComingSoonPage } from '@/modules/placeholder/ComingSoonPage'
import { MetricsPage } from '@/modules/tickets/pages/MetricsPage'
import { NewTicketPage } from '@/modules/tickets/pages/NewTicketPage'
import { TicketDetailPage } from '@/modules/tickets/pages/TicketDetailPage'
import { TicketsListPage } from '@/modules/tickets/pages/TicketsListPage'

function AdminOnly({ children }: { children: ReactNode }) {
  const { user } = useAuth()
  return user?.role === 'admin' ? children : <Navigate to="/tickets" replace />
}

function StaffOnly({ children }: { children: ReactNode }) {
  const { user } = useAuth()
  return isStaff(user) ? children : <Navigate to="/tickets" replace />
}

export function App() {
  const { status, error, tenant } = useAuth()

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
  if (status === 'no-tenant') return <NoTenantScreen />
  if (status === 'suspended') return <SuspendedScreen company={tenant?.name} />

  return (
    <BrowserRouter>
      <Routes>
        <Route path="convite/:token" element={<AcceptInvitePage />} />
        {status === 'anonymous' ? (
          <Route path="*" element={<LoginPage />} />
        ) : (
        <Route element={<AppLayout />}>
          <Route index element={<Navigate to="/tickets" replace />} />
          <Route path="tickets" element={<TicketsListPage />} />
          <Route path="conta" element={<AccountPage />} />
          <Route path="tickets/novo" element={<NewTicketPage />} />
          <Route path="tickets/:id" element={<TicketDetailPage />} />
          <Route
            path="metricas"
            element={
              <StaffOnly>
                <MetricsPage />
              </StaffOnly>
            }
          />
          <Route
            path="estoque"
            element={
              <StaffOnly>
                <InventoryListPage />
              </StaffOnly>
            }
          />
          <Route
            path="estoque/:id"
            element={
              <StaffOnly>
                <InventoryItemPage />
              </StaffOnly>
            }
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
          <Route
            path="admin/sla"
            element={
              <AdminOnly>
                <SlaSettingsPage />
              </AdminOnly>
            }
          />
          <Route path="*" element={<Navigate to="/tickets" replace />} />
        </Route>
        )}
      </Routes>
    </BrowserRouter>
  )
}
