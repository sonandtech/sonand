import { useState } from 'react'
import { Link, NavLink, Outlet, useLocation } from 'react-router-dom'
import { BarChart3, Boxes, KeyRound, LogOut, Menu, Receipt, Ticket, Timer, UserCog, Users, X } from 'lucide-react'
import { Button } from '@/components/ui/button'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import { useAuth, useCurrentUser } from '@/lib/auth'
import { initials } from '@/lib/format'
import { isStaff, ROLE_LABEL } from '@/lib/types'
import { cn } from '@/lib/utils'
import { Logo } from './Logo'

const NAV: { to: string; label: string; icon: typeof Ticket; soon?: boolean; staffOnly?: boolean }[] = [
  { to: '/tickets', label: 'Tickets', icon: Ticket },
  { to: '/estoque', label: 'Estoque', icon: Boxes, staffOnly: true },
  { to: '/acessos', label: 'Acessos', icon: KeyRound, soon: true },
  { to: '/contas', label: 'Contas a Pagar', icon: Receipt, soon: true },
]

function NavItem({
  to,
  label,
  icon: Icon,
  soon,
  sub,
}: {
  to: string
  label: string
  icon: typeof Ticket
  soon?: boolean
  sub?: boolean
}) {
  return (
    <NavLink
      to={to}
      className={({ isActive }) =>
        cn(
          'flex items-center gap-3 rounded-md px-3 py-2 text-sm font-medium transition-colors',
          sub && 'ml-4 py-1.5 text-[13px]',
          isActive
            ? 'bg-sidebar-accent text-sidebar-accent-foreground'
            : 'text-sidebar-foreground hover:bg-sidebar-accent/60 hover:text-sidebar-accent-foreground',
        )
      }
    >
      <Icon className="size-4.5 shrink-0" />
      <span className="flex-1">{label}</span>
      {soon && <span className="rounded bg-white/10 px-1.5 py-0.5 text-[10px] tracking-wide text-sidebar-muted uppercase">Em breve</span>}
    </NavLink>
  )
}

export function AppLayout() {
  const user = useCurrentUser()
  const { logout, tenant } = useAuth()
  const [open, setOpen] = useState(false)
  const location = useLocation()
  const [lastPath, setLastPath] = useState(location.pathname)
  if (lastPath !== location.pathname) {
    setLastPath(location.pathname)
    setOpen(false)
  }

  const sidebar = (
    <div className="flex h-full flex-col bg-sidebar text-sidebar-accent-foreground">
      <div className="flex h-16 items-center px-5">
        <Logo />
      </div>
      <nav className="flex-1 space-y-1 px-3 py-2" aria-label="Módulos">
        {NAV.filter((n) => !n.staffOnly || isStaff(user)).map((n) => (
          <div key={n.to} className="space-y-1">
            <NavItem to={n.to} label={n.label} icon={n.icon} soon={n.soon} />
            {n.to === '/tickets' && isStaff(user) && <NavItem to="/metricas" label="Métricas" icon={BarChart3} sub />}
          </div>
        ))}
        {user.role === 'admin' && (
          <>
            <div className="px-3 pt-5 pb-1 text-[11px] font-medium tracking-wide text-sidebar-muted uppercase">Administração</div>
            <NavItem to="/admin/usuarios" label="Usuários" icon={Users} />
            <NavItem to="/admin/sla" label="SLA" icon={Timer} />
          </>
        )}
      </nav>
    </div>
  )

  return (
    <div className="flex min-h-svh">
      <aside className="fixed inset-y-0 left-0 hidden w-60 lg:block">{sidebar}</aside>
      {open && (
        <div className="fixed inset-0 z-40 lg:hidden">
          <div className="absolute inset-0 bg-black/40" onClick={() => setOpen(false)} />
          <aside className="absolute inset-y-0 left-0 w-64 shadow-xl">{sidebar}</aside>
        </div>
      )}

      <div className="flex min-w-0 flex-1 flex-col lg:pl-60">
        <header className="sticky top-0 z-30 flex h-16 items-center gap-3 border-b bg-background/90 px-4 backdrop-blur sm:px-6">
          <Button variant="ghost" size="icon" className="lg:hidden" onClick={() => setOpen((o) => !o)} aria-label="Abrir menu">
            {open ? <X /> : <Menu />}
          </Button>
          <div className="min-w-0 flex-1 truncate text-sm font-medium text-muted-foreground">{tenant?.name}</div>
          <DropdownMenu>
            <DropdownMenuTrigger asChild>
              <button className="flex items-center gap-2.5 rounded-md px-2 py-1.5 text-left hover:bg-accent">
                <span className="flex size-8 items-center justify-center rounded-full bg-primary text-xs font-semibold text-primary-foreground">
                  {initials(user.name)}
                </span>
                <span className="hidden text-sm leading-tight sm:block">
                  <span className="block font-medium">{user.name}</span>
                  <span className="block text-xs text-muted-foreground">{ROLE_LABEL[user.role]}</span>
                </span>
              </button>
            </DropdownMenuTrigger>
            <DropdownMenuContent align="end" className="w-56">
              <DropdownMenuLabel>
                <div className="font-medium">{user.name}</div>
                <div className="text-xs font-normal text-muted-foreground">{user.email}</div>
              </DropdownMenuLabel>
              <DropdownMenuSeparator />
              <DropdownMenuItem asChild>
                <Link to="/conta">
                  <UserCog /> Minha conta
                </Link>
              </DropdownMenuItem>
              <DropdownMenuItem onSelect={logout}>
                <LogOut /> Sair
              </DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenu>
        </header>
        <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-6 sm:px-6">
          <Outlet />
        </main>
      </div>
    </div>
  )
}
