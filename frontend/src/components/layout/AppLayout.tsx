import { useEffect, useRef, useState, type CSSProperties, type ReactNode } from 'react'
import { Link, NavLink, Outlet, useLocation, useSearchParams } from 'react-router-dom'
import {
  BarChart3,
  Boxes,
  Building2,
  CalendarDays,
  Check,
  KeyRound,
  LayoutDashboard,
  LogOut,
  Mail,
  Menu,
  Monitor,
  Moon,
  PanelLeftClose,
  PanelLeftOpen,
  Plug,
  Receipt,
  Sun,
  Ticket,
  Timer,
  UserCog,
  Users,
  X,
  type LucideIcon,
} from 'lucide-react'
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
import { useTheme, type ThemeMode } from '@/lib/theme'
import { isStaff, ROLE_LABEL, type User } from '@/lib/types'
import { cn } from '@/lib/utils'
import { useDashboard } from '@/modules/tickets/api'
import { STATUS_TABS } from '@/modules/tickets/filters'
import { Logo, LogoMark } from './Logo'

type Item = {
  to: string
  label: string
  icon: LucideIcon
  /** animação do ícone ao passar o mouse */
  anim: string
  show?: (u: User) => boolean
}

const staff = (u: User) => isStaff(u)
const admin = (u: User) => u.role === 'admin'
const payables = (u: User) => !!u.can_payables

const GROUPS: { label: string; items: Item[] }[] = [
  {
    label: 'Visão geral',
    items: [{ to: '/dashboards', label: 'Dashboards', icon: LayoutDashboard, anim: 'group-hover/item:animate-pop' }],
  },
  {
    label: 'Atendimento',
    items: [
      { to: '/tickets', label: 'Tickets', icon: Ticket, anim: 'group-hover/item:animate-wiggle' },
      { to: '/metricas', label: 'Métricas', icon: BarChart3, anim: 'group-hover/item:animate-hop', show: staff },
    ],
  },
  {
    label: 'Operação',
    items: [
      { to: '/estoque', label: 'Estoque', icon: Boxes, anim: 'group-hover/item:animate-hop', show: staff },
      { to: '/acessos', label: 'Acessos', icon: KeyRound, anim: 'group-hover/item:animate-turn' },
    ],
  },
  {
    label: 'Financeiro',
    items: [{ to: '/contas', label: 'Contas a Pagar', icon: Receipt, anim: 'group-hover/item:animate-nudge', show: payables }],
  },
  {
    label: 'Administração',
    items: [
      { to: '/admin/usuarios', label: 'Usuários', icon: Users, anim: 'group-hover/item:animate-pop', show: admin },
      { to: '/admin/setores', label: 'Setores', icon: Building2, anim: 'group-hover/item:animate-hop', show: admin },
      { to: '/admin/email', label: 'Chamados por e-mail', icon: Mail, anim: 'group-hover/item:animate-wiggle', show: admin },
      { to: '/admin/api', label: 'Integrações (API)', icon: Plug, anim: 'group-hover/item:animate-nudge', show: admin },
      { to: '/admin/sla', label: 'SLA', icon: Timer, anim: 'group-hover/item:animate-ring', show: admin },
    ],
  },
]

const PIN_KEY = 'sonand-menu-fixo'
const COLLAPSED = 76
const EXPANDED = 264

function readPinned() {
  try {
    return localStorage.getItem(PIN_KEY) === '1'
  } catch {
    return false
  }
}

/** Menu lateral: recolhido mostra só os ícones; abre ao passar o mouse ou ao fixar. */
export function AppLayout() {
  const user = useCurrentUser()
  const { logout, tenant } = useAuth()
  const location = useLocation()
  const [pinned, setPinned] = useState(readPinned)
  const [hover, setHover] = useState(false)
  const [focusIn, setFocusIn] = useState(false)
  const [mobileOpen, setMobileOpen] = useState(false)
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined)
  const [lastPath, setLastPath] = useState(location.pathname)
  if (lastPath !== location.pathname) {
    setLastPath(location.pathname)
    setMobileOpen(false)
  }
  useEffect(() => () => clearTimeout(timer.current), [])

  const expanded = pinned || hover || focusIn
  const togglePin = () => {
    const next = !pinned
    setPinned(next)
    setHover(false)
    try {
      localStorage.setItem(PIN_KEY, next ? '1' : '0')
    } catch {
      /* sem armazenamento: vale até recarregar */
    }
  }
  const onEnter = () => {
    clearTimeout(timer.current)
    timer.current = setTimeout(() => setHover(true), 90)
  }
  const onLeave = () => {
    clearTimeout(timer.current)
    timer.current = setTimeout(() => setHover(false), 220)
  }

  return (
    <div className="min-h-svh">
      {/* computador: trilho de ícones que abre por cima do conteúdo */}
      <aside
        className={cn(
          'fixed inset-y-0 left-0 z-40 hidden border-r bg-sidebar transition-[width,box-shadow] duration-300 ease-[cubic-bezier(0.2,0.8,0.2,1)] lg:block',
          expanded && !pinned && 'shadow-[8px_0_32px_-12px_hsl(var(--shadow-color)/0.25)]',
        )}
        style={{ width: expanded ? EXPANDED : COLLAPSED }}
        onMouseEnter={onEnter}
        onMouseLeave={onLeave}
        onFocus={() => setFocusIn(true)}
        onBlur={(e) => !e.currentTarget.contains(e.relatedTarget) && setFocusIn(false)}
      >
        <Sidebar user={user} expanded={expanded} pinned={pinned} onTogglePin={togglePin} />
      </aside>

      {/* celular: gaveta */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden">
          <div className="absolute inset-0 animate-in bg-black/40 fade-in-0" onClick={() => setMobileOpen(false)} />
          <aside className="absolute inset-y-0 left-0 w-72 animate-in border-r bg-sidebar shadow-xl duration-300 slide-in-from-left">
            <Sidebar user={user} expanded mobile />
          </aside>
        </div>
      )}

      <div
        className="flex min-h-svh min-w-0 flex-col transition-[padding] duration-300 ease-[cubic-bezier(0.2,0.8,0.2,1)] lg:pl-[var(--menu-w)]"
        style={{ '--menu-w': `${pinned ? EXPANDED : COLLAPSED}px` } as CSSProperties}
      >
        <header className="sticky top-0 z-30 flex h-16 items-center gap-3 border-b bg-background/85 px-4 backdrop-blur-md sm:px-8">
          <Button
            variant="ghost"
            size="icon"
            className="lg:hidden"
            onClick={() => setMobileOpen((o) => !o)}
            aria-label={mobileOpen ? 'Fechar menu' : 'Abrir menu'}
          >
            {mobileOpen ? <X /> : <Menu />}
          </Button>
          <Link to="/tickets" className="lg:hidden" aria-label="Início">
            <LogoMark className="size-7" />
          </Link>
          <div className="flex min-w-0 flex-1 items-center gap-2 text-sm text-muted-foreground">
            <Building2 className="hidden size-4 shrink-0 sm:block" aria-hidden />
            <span className="truncate font-medium">{tenant?.name}</span>
          </div>
          <ThemeToggle />
          <DropdownMenu>
            <DropdownMenuTrigger asChild>
              <button className="group flex items-center gap-2.5 rounded-xl px-2 py-1.5 text-left transition-colors hover:bg-accent">
                <span className="flex size-9 items-center justify-center rounded-full bg-primary text-xs font-semibold text-primary-foreground transition-transform group-hover:scale-105">
                  {initials(user.name)}
                </span>
                <span className="hidden text-sm leading-tight sm:block">
                  <span className="block font-medium text-heading">{user.name}</span>
                  <span className="block text-xs text-muted-foreground">{ROLE_LABEL[user.role]}</span>
                </span>
              </button>
            </DropdownMenuTrigger>
            <DropdownMenuContent align="end" className="w-60">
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
              <DropdownMenuSeparator />
              <ThemeChoices />
              <DropdownMenuSeparator />
              <DropdownMenuItem onSelect={logout}>
                <LogOut /> Sair
              </DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenu>
        </header>
        <main key={location.pathname} className="mx-auto w-full max-w-7xl flex-1 animate-rise px-4 py-8 sm:px-8">
          <Outlet />
        </main>
      </div>
    </div>
  )
}

function Sidebar({
  user,
  expanded,
  pinned,
  mobile,
  onTogglePin,
}: {
  user: User
  expanded: boolean
  pinned?: boolean
  mobile?: boolean
  onTogglePin?: () => void
}) {
  const { data: counts } = useDashboard(isStaff(user))
  const pending = counts ? counts.open + counts.in_progress + counts.waiting_user : 0
  const groups = GROUPS.map((g) => ({ ...g, items: g.items.filter((i) => !i.show || i.show(user)) })).filter((g) => g.items.length)

  return (
    <div className="flex h-full flex-col overflow-hidden">
      <div className="flex h-16 shrink-0 items-center px-[22px]">
        <Link to="/tickets" aria-label="Sonand — início" className="rounded-lg">
          {expanded ? <Logo className="animate-in fade-in-0 duration-300" /> : <LogoMark />}
        </Link>
      </div>
      <nav className="flex-1 space-y-5 overflow-x-hidden overflow-y-auto px-3 py-3" aria-label="Módulos">
        {groups.map((g) => (
          <div key={g.label} className="space-y-1">
            <div className="relative h-5 px-3">
              <span
                className={cn(
                  'absolute inset-x-3 top-1/2 h-px -translate-y-1/2 bg-border transition-opacity duration-200',
                  expanded ? 'opacity-0' : 'opacity-100',
                )}
              />
              <span
                className={cn(
                  'block text-[11px] font-semibold tracking-[0.08em] whitespace-nowrap text-sidebar-muted uppercase transition-opacity duration-200',
                  expanded ? 'opacity-100 delay-100' : 'opacity-0',
                )}
              >
                {g.label}
              </span>
            </div>
            {g.items.map((item) => (
              <div key={item.to}>
                <NavItem item={item} expanded={expanded} badge={item.to === '/tickets' ? pending : 0} />
                {item.to === '/tickets' && <TicketFilters expanded={expanded} />}
              </div>
            ))}
          </div>
        ))}
      </nav>
      {!mobile && onTogglePin && (
        <div className="shrink-0 border-t p-3">
          <button
            type="button"
            onClick={onTogglePin}
            className="group/item flex h-11 w-full items-center gap-3 rounded-xl px-[14px] text-sm font-medium text-sidebar-muted transition-colors hover:bg-sidebar-accent hover:text-sidebar-accent-foreground"
            aria-pressed={pinned}
          >
            {pinned ? (
              <PanelLeftClose className="size-5 shrink-0 group-hover/item:animate-nudge" />
            ) : (
              <PanelLeftOpen className="size-5 shrink-0 group-hover/item:animate-nudge" />
            )}
            <Label show={expanded}>{pinned ? 'Recolher menu' : 'Manter menu aberto'}</Label>
          </button>
        </div>
      )}
    </div>
  )
}

function Label({ show, children }: { show: boolean; children: ReactNode }) {
  return (
    <span
      className={cn(
        'min-w-0 flex-1 truncate text-left whitespace-nowrap transition-[opacity,transform] duration-200',
        show ? 'translate-x-0 opacity-100 delay-75' : '-translate-x-1 opacity-0',
      )}
    >
      {children}
    </span>
  )
}

function NavItem({ item, expanded, badge }: { item: Item; expanded: boolean; badge: number }) {
  const Icon = item.icon
  return (
    <NavLink
      to={item.to}
      title={expanded ? undefined : item.label}
      className={({ isActive }) =>
        cn(
          'group/item relative flex h-11 items-center gap-3 rounded-xl px-[14px] text-sm font-medium transition-colors duration-200',
          isActive
            ? 'bg-sidebar-accent text-sidebar-accent-foreground'
            : 'text-sidebar-foreground hover:bg-sidebar-accent/60 hover:text-sidebar-accent-foreground',
        )
      }
    >
      {({ isActive }) => (
        <>
          <span
            className={cn(
              'absolute top-1/2 -left-3 h-6 w-1 -translate-y-1/2 rounded-r-full bg-primary transition-transform duration-300',
              isActive ? 'scale-y-100' : 'scale-y-0',
            )}
          />
          <span className="relative">
            <Icon className={cn('size-5 shrink-0', item.anim)} strokeWidth={isActive ? 2.2 : 1.8} />
            {badge > 0 && !expanded && <span className="absolute -top-1 -right-1 size-2.5 rounded-full bg-coral ring-2 ring-sidebar" />}
          </span>
          <Label show={expanded}>{item.label}</Label>
          {badge > 0 && expanded && (
            <span className="animate-in rounded-full bg-primary/10 px-2 py-0.5 text-xs font-semibold text-primary tabular-nums zoom-in-75 dark:bg-primary/20">
              {badge}
            </span>
          )}
        </>
      )}
    </NavLink>
  )
}

/** Atalhos de filtro que aparecem sob "Tickets" quando a lista está aberta. */
function TicketFilters({ expanded }: { expanded: boolean }) {
  const location = useLocation()
  const [params] = useSearchParams()
  const onList = location.pathname === '/tickets'
  const open = expanded && location.pathname.startsWith('/tickets')
  const current = onList ? (params.get('status') ?? '') : null
  const hasDate = onList && (params.get('de') || params.get('ate'))

  const withStatus = (key: string) => {
    const next = onList ? new URLSearchParams(params) : new URLSearchParams()
    if (key) next.set('status', key)
    else next.delete('status')
    next.delete('page')
    const qs = next.toString()
    return qs ? `/tickets?${qs}` : '/tickets'
  }

  return (
    <div
      className={cn(
        'grid transition-[grid-template-rows,opacity] duration-300 ease-[cubic-bezier(0.2,0.8,0.2,1)]',
        open ? 'grid-rows-[1fr] opacity-100' : 'grid-rows-[0fr] opacity-0',
      )}
      aria-hidden={!open}
    >
      <ul className="ml-[25px] min-h-0 space-y-0.5 overflow-hidden border-l pl-3" aria-label="Filtrar tickets">
        {STATUS_TABS.map((t, i) => (
          <li key={t.key} style={{ transitionDelay: open ? `${60 + i * 35}ms` : '0ms' }} className={cn('transition-[opacity,transform] duration-300', open ? 'translate-x-0 opacity-100' : '-translate-x-2 opacity-0')}>
            <Link
              to={withStatus(t.key)}
              tabIndex={open ? 0 : -1}
              className={cn(
                'flex h-9 items-center gap-2 rounded-lg px-3 text-[13px] whitespace-nowrap transition-colors',
                current === t.key ? 'font-semibold text-primary' : 'text-sidebar-foreground hover:bg-sidebar-accent/60 hover:text-sidebar-accent-foreground',
              )}
            >
              <span className={cn('size-1.5 rounded-full transition-all', current === t.key ? 'scale-100 bg-primary' : 'scale-75 bg-border')} />
              {t.label}
            </Link>
          </li>
        ))}
        <li
          style={{ transitionDelay: open ? `${60 + STATUS_TABS.length * 35}ms` : '0ms' }}
          className={cn('transition-[opacity,transform] duration-300', open ? 'translate-x-0 opacity-100' : '-translate-x-2 opacity-0')}
        >
          <Link
            to={onList ? `/tickets?${params.toString()}` : '/tickets'}
            state={{ openDate: true }}
            tabIndex={open ? 0 : -1}
            className={cn(
              'group/item flex h-9 items-center gap-2 rounded-lg px-3 text-[13px] whitespace-nowrap transition-colors',
              hasDate ? 'font-semibold text-primary' : 'text-sidebar-foreground hover:bg-sidebar-accent/60 hover:text-sidebar-accent-foreground',
            )}
          >
            <CalendarDays className="size-3.5 group-hover/item:animate-pop" />
            Por data
          </Link>
        </li>
      </ul>
    </div>
  )
}

function ThemeToggle() {
  const { isDark, toggle } = useTheme()
  return (
    <Button
      variant="ghost"
      size="icon"
      className="relative size-10 overflow-hidden rounded-xl"
      onClick={toggle}
      aria-label={isDark ? 'Mudar para modo claro' : 'Mudar para modo escuro'}
      title={isDark ? 'Modo claro' : 'Modo escuro'}
    >
      <Sun
        className={cn(
          'absolute size-[18px] transition-all duration-500 ease-[cubic-bezier(0.3,1.4,0.5,1)]',
          isDark ? 'scale-100 rotate-0 opacity-100' : 'scale-50 -rotate-90 opacity-0',
        )}
      />
      <Moon
        className={cn(
          'absolute size-[18px] transition-all duration-500 ease-[cubic-bezier(0.3,1.4,0.5,1)]',
          isDark ? 'scale-50 rotate-90 opacity-0' : 'scale-100 rotate-0 opacity-100',
        )}
      />
    </Button>
  )
}

const THEME_OPTIONS: { mode: ThemeMode; label: string; icon: LucideIcon }[] = [
  { mode: 'light', label: 'Claro', icon: Sun },
  { mode: 'dark', label: 'Escuro', icon: Moon },
  { mode: 'system', label: 'Automático (sistema)', icon: Monitor },
]

function ThemeChoices() {
  const { mode, setMode } = useTheme()
  return (
    <>
      <DropdownMenuLabel className="text-xs font-normal text-muted-foreground">Aparência</DropdownMenuLabel>
      {THEME_OPTIONS.map(({ mode: m, label, icon: Icon }) => (
        <DropdownMenuItem key={m} onSelect={(e) => (e.preventDefault(), setMode(m))}>
          <Icon /> <span className="flex-1">{label}</span>
          {mode === m && <Check className="text-primary" />}
        </DropdownMenuItem>
      ))}
    </>
  )
}
