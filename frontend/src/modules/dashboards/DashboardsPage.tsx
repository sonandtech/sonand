import { useState, type DragEvent } from 'react'
import { ArrowLeft, ArrowRight, Check, GripVertical, LayoutDashboard, Loader2, Pencil, Plus, Table2, Trash2, X } from 'lucide-react'
import { toast } from 'sonner'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover'
import { Skeleton } from '@/components/ui/skeleton'
import { useCurrentUser } from '@/lib/auth'
import { isStaff } from '@/lib/types'
import { cn } from '@/lib/utils'
import { useCreateDashboard, useDashboards, useDeleteDashboard, useUpdateDashboard } from './api'
import { canUseWidget, SIZE_LABEL, WIDGETS, WIDGET_TYPES, type WidgetInfo } from './catalog'
import { addWidget, defaultWidgets, moveWidget } from './layout'
import type { Dashboard, Period, Widget, WidgetSize, WidgetType } from './types'
import {
  AccessWidget,
  InventoryWidget,
  MyAccessWidget,
  MyQueueWidget,
  PayablesWidget,
  RecentTicketsWidget,
  TicketsByCategoryWidget,
  TicketsByPriorityWidget,
  TicketsOverviewWidget,
  TicketsSlaWidget,
  TicketsTrendWidget,
} from './widgets/Widgets'

const SIZE_CLASS: Record<WidgetSize, string> = {
  s: 'col-span-1',
  m: 'md:col-span-2',
  l: 'md:col-span-2 xl:col-span-3',
}
const PERIODS: Period[] = [7, 30, 90]

/** Painel que ainda não foi salvo (quem nunca personalizou vê o padrão). */
const DRAFT_ID = 0

export function DashboardsPage() {
  const user = useCurrentUser()
  const staff = isStaff(user)
  const { data, isLoading } = useDashboards()
  const create = useCreateDashboard()
  const update = useUpdateDashboard()
  const remove = useDeleteDashboard()

  const boards: Dashboard[] = data?.length
    ? data
    : [{ id: DRAFT_ID, name: 'Meu painel', widgets: defaultWidgets(staff, !!user.can_payables), position: 0, updated_at: '' }]
  const [selected, setSelected] = useState<number | null>(null)
  const current = boards.find((b) => b.id === selected) ?? boards[0]

  const [draft, setDraft] = useState<{ name: string; widgets: Widget[] } | null>(null)
  const editing = draft !== null
  const widgets = draft?.widgets ?? current.widgets
  const [tables, setTables] = useState<Record<string, boolean>>({})
  const [drag, setDrag] = useState<{ from: number; over: number } | null>(null)
  const [fresh, setFresh] = useState<string | null>(null)
  const saving = create.isPending || update.isPending

  /** Grava o painel atual; o padrão ainda não salvo vira um painel de verdade. */
  async function persist(changes: { name?: string; widgets?: Widget[] }) {
    if (current.id === DRAFT_ID) {
      const made = await create.mutateAsync({ name: changes.name ?? current.name, widgets: changes.widgets ?? current.widgets })
      setSelected(made.id)
    } else {
      await update.mutateAsync({ id: current.id, ...changes })
    }
  }

  const fail = (e: unknown) => toast.error(e instanceof Error ? e.message : 'Não foi possível salvar o painel')

  async function save() {
    if (!draft) return
    const name = draft.name.trim() || 'Sem nome'
    try {
      await persist({ name, widgets: draft.widgets })
      setDraft(null)
      toast.success('Painel salvo')
    } catch (e) {
      fail(e)
    }
  }

  async function newBoard() {
    try {
      if (current.id === DRAFT_ID) await create.mutateAsync({ name: current.name, widgets: current.widgets })
      const made = await create.mutateAsync({ name: `Painel ${boards.length + 1}`, widgets: [] })
      setSelected(made.id)
      setDraft({ name: made.name, widgets: [] })
    } catch (e) {
      fail(e)
    }
  }

  async function deleteBoard() {
    if (current.id === DRAFT_ID) return setDraft(null)
    try {
      await remove.mutateAsync(current.id)
      setDraft(null)
      setSelected(null)
      toast.success('Painel excluído')
    } catch (e) {
      fail(e)
    }
  }

  const setWidgets = (fn: (w: Widget[]) => Widget[]) => setDraft((d) => (d ? { ...d, widgets: fn(d.widgets) } : d))
  const changeWidget = (id: string, patch: Partial<Widget>) => {
    if (editing) return setWidgets((ws) => ws.map((w) => (w.id === id ? { ...w, ...patch } : w)))
    // fora da edição, só o período muda — e já fica salvo
    persist({ widgets: current.widgets.map((w) => (w.id === id ? { ...w, ...patch } : w)) }).catch(fail)
  }
  const add = (type: WidgetType) => {
    const info = WIDGETS[type]
    const next = addWidget(widgets, type, info.size, info.period ? 30 : undefined)
    setFresh(next[next.length - 1].id)
    setDraft((d) => ({ name: d?.name ?? current.name, widgets: next }))
  }

  const onDragStart = (i: number) => (e: DragEvent) => {
    e.dataTransfer.effectAllowed = 'move'
    e.dataTransfer.setData('text/plain', String(i))
    setDrag({ from: i, over: i })
  }
  const onDragOver = (i: number) => (e: DragEvent) => {
    if (!drag) return
    e.preventDefault()
    if (drag.over !== i) setDrag({ ...drag, over: i })
  }
  const onDrop = () => {
    if (drag) setWidgets((ws) => moveWidget(ws, drag.from, drag.over))
    setDrag(null)
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-3xl font-semibold">Dashboards</h1>
          <p className="text-sm text-muted-foreground">Monte seus painéis com os números que importam para você.</p>
        </div>
        <div className="flex flex-wrap gap-2">
          {editing ? (
            <>
              <AddWidgetButton allowed={(t) => canUseWidget(t, user)} widgets={widgets} onAdd={add} />
              <Button variant="ghost" onClick={() => setDraft(null)} disabled={saving}>
                Cancelar
              </Button>
              <Button onClick={save} disabled={saving}>
                {saving ? <Loader2 className="animate-spin" /> : <Check />} Salvar painel
              </Button>
            </>
          ) : (
            <Button variant="outline" className="group" onClick={() => setDraft({ name: current.name, widgets: current.widgets })} disabled={isLoading}>
              <Pencil className="group-hover:animate-wiggle" /> Personalizar
            </Button>
          )}
        </div>
      </div>

      {/* abas dos painéis */}
      <div className="flex flex-wrap items-center gap-2" role="tablist" aria-label="Painéis">
        {boards.map((b) => {
          const on = b.id === current.id
          return (
            <button
              key={b.id}
              type="button"
              role="tab"
              aria-selected={on}
              disabled={editing && !on}
              onClick={() => setSelected(b.id)}
              className={cn(
                'inline-flex h-9 items-center gap-2 rounded-full border px-4 text-sm font-medium transition-all duration-200 active:scale-95 disabled:opacity-40',
                on ? 'border-primary bg-primary text-primary-foreground shadow-sm shadow-primary/20' : 'bg-card hover:border-primary/40 hover:text-primary',
              )}
            >
              <LayoutDashboard className="size-4" />
              {on && draft ? draft.name || 'Sem nome' : b.name}
            </button>
          )
        })}
        {!editing && boards.length < 10 && (
          <button
            type="button"
            onClick={newBoard}
            disabled={saving || isLoading}
            className="group inline-flex h-9 items-center gap-1.5 rounded-full border border-dashed px-4 text-sm text-muted-foreground transition-colors hover:border-primary/50 hover:text-primary"
          >
            <Plus className="size-4 transition-transform duration-300 group-hover:rotate-90" /> Novo painel
          </button>
        )}
      </div>

      {draft && (
        <div className="flex animate-rise flex-wrap items-end gap-3 rounded-2xl border border-dashed border-primary/40 bg-accent/30 p-4">
          <div className="min-w-56 flex-1 space-y-1.5">
            <label htmlFor="board-name" className="text-sm font-medium">
              Nome do painel
            </label>
            <Input id="board-name" value={draft.name} maxLength={60} onChange={(e) => setDraft({ ...draft, name: e.target.value })} />
          </div>
          <p className="flex-[2] basis-72 text-sm text-muted-foreground">
            Arraste os widgets para reorganizar, ou use as setas. Escolha o tamanho de cada um e remova o que não usar.
          </p>
          <DeleteBoard onConfirm={deleteBoard} disabled={saving || remove.isPending} />
        </div>
      )}

      {isLoading ? (
        <div className="grid grid-cols-1 gap-5 md:grid-cols-2 xl:grid-cols-3">
          {Array.from({ length: 3 }).map((_, i) => (
            <Skeleton key={i} className="h-56 rounded-2xl" />
          ))}
        </div>
      ) : widgets.length === 0 ? (
        <div className="flex flex-col items-center gap-3 rounded-2xl border border-dashed px-6 py-16 text-center">
          <LayoutDashboard className="size-10 text-muted-foreground" />
          <p className="font-medium text-heading">Painel vazio</p>
          <p className="max-w-sm text-sm text-muted-foreground">Adicione widgets de chamados, estoque, acessos ou contas para acompanhar o que importa.</p>
          {editing ? (
            <AddWidgetButton allowed={(t) => canUseWidget(t, user)} widgets={widgets} onAdd={add} />
          ) : (
            <Button onClick={() => setDraft({ name: current.name, widgets: [] })}>
              <Plus /> Adicionar widgets
            </Button>
          )}
        </div>
      ) : (
        <div
          className={cn('grid grid-cols-1 gap-5 md:grid-cols-2 xl:grid-cols-3', !editing && 'grid-flow-row-dense')}
          onDragEnd={() => setDrag(null)}
        >
          {widgets.map((w, i) => {
            const info = WIDGETS[w.type]
            if (!canUseWidget(w.type, user)) return null
            return (
              <WidgetCard
                key={w.id}
                widget={w}
                info={info}
                index={i}
                count={widgets.length}
                editing={editing}
                fresh={fresh === w.id}
                dragging={drag?.from === i}
                dropTarget={!!drag && drag.over === i && drag.from !== i}
                table={!!tables[w.id]}
                onTable={() => setTables((t) => ({ ...t, [w.id]: !t[w.id] }))}
                onChange={(patch) => changeWidget(w.id, patch)}
                onMove={(to) => setWidgets((ws) => moveWidget(ws, i, to))}
                onRemove={() => setWidgets((ws) => ws.filter((x) => x.id !== w.id))}
                dnd={editing ? { onDragStart: onDragStart(i), onDragOver: onDragOver(i), onDrop } : undefined}
              />
            )
          })}
        </div>
      )}
    </div>
  )
}

function WidgetCard({
  widget,
  info,
  index,
  count,
  editing,
  fresh,
  dragging,
  dropTarget,
  table,
  onTable,
  onChange,
  onMove,
  onRemove,
  dnd,
}: {
  widget: Widget
  info: WidgetInfo
  index: number
  count: number
  editing: boolean
  fresh: boolean
  dragging: boolean
  dropTarget: boolean
  table: boolean
  onTable: () => void
  onChange: (patch: Partial<Widget>) => void
  onMove: (to: number) => void
  onRemove: () => void
  dnd?: { onDragStart: (e: DragEvent) => void; onDragOver: (e: DragEvent) => void; onDrop: () => void }
}) {
  const Icon = info.icon
  const period = widget.period ?? 30
  return (
    <section
      aria-label={info.title}
      draggable={editing}
      onDragStart={dnd?.onDragStart}
      onDragOver={dnd?.onDragOver}
      onDrop={dnd?.onDrop}
      className={cn(
        'group @container flex animate-rise flex-col gap-4 rounded-2xl border bg-card p-5 shadow-xs transition-all duration-300',
        SIZE_CLASS[widget.size],
        !editing && 'hover:shadow-md',
        editing && 'cursor-grab border-dashed active:cursor-grabbing',
        dragging && 'scale-[0.98] opacity-40',
        dropTarget && 'ring-2 ring-primary ring-offset-2 ring-offset-background',
        fresh && 'ring-2 ring-primary/30',
      )}
      style={{ animationDelay: editing ? undefined : `${index * 50}ms` }}
    >
      <header className="flex flex-wrap items-center gap-2">
        {editing && <GripVertical className="size-4 shrink-0 text-muted-foreground" aria-hidden />}
        <span className="flex size-8 shrink-0 items-center justify-center rounded-lg bg-accent text-accent-foreground">
          <Icon className={cn('size-4', info.anim)} />
        </span>
        <h2 className="min-w-0 flex-1 truncate text-base font-semibold">{info.title}</h2>

        {info.table && !editing && (
          <button
            type="button"
            onClick={onTable}
            aria-pressed={table}
            title={table ? 'Ver gráfico' : 'Ver tabela'}
            aria-label={table ? 'Ver gráfico' : 'Ver tabela'}
            className={cn('flex size-8 items-center justify-center rounded-lg transition-colors hover:bg-accent', table && 'bg-accent text-accent-foreground')}
          >
            <Table2 className="size-4" />
          </button>
        )}
        {info.period && (
          <div className="flex rounded-lg bg-muted p-0.5 text-xs" role="group" aria-label="Período">
            {PERIODS.map((p) => (
              <button
                key={p}
                type="button"
                aria-pressed={period === p}
                onClick={() => onChange({ period: p })}
                className={cn(
                  'rounded-md px-2 py-1 font-medium transition-all',
                  period === p ? 'bg-card text-heading shadow-xs' : 'text-muted-foreground hover:text-foreground',
                )}
              >
                {p}d
              </button>
            ))}
          </div>
        )}
      </header>

      {editing && (
        <div className="flex flex-wrap items-center gap-2 rounded-xl bg-muted/60 p-2" onDragStart={(e) => e.stopPropagation()}>
          <div className="flex rounded-lg bg-card p-0.5 text-xs shadow-xs" role="group" aria-label="Tamanho">
            {(Object.keys(SIZE_LABEL) as WidgetSize[]).map((s) => (
              <button
                key={s}
                type="button"
                aria-pressed={widget.size === s}
                onClick={() => onChange({ size: s })}
                className={cn(
                  'rounded-md px-2.5 py-1 font-medium transition-all',
                  widget.size === s ? 'bg-primary text-primary-foreground' : 'text-muted-foreground hover:text-foreground',
                )}
              >
                {SIZE_LABEL[s]}
              </button>
            ))}
          </div>
          <div className="ml-auto flex gap-1">
            <Button variant="ghost" size="icon" className="size-8" disabled={index === 0} onClick={() => onMove(index - 1)} aria-label="Mover para antes">
              <ArrowLeft />
            </Button>
            <Button variant="ghost" size="icon" className="size-8" disabled={index === count - 1} onClick={() => onMove(index + 1)} aria-label="Mover para depois">
              <ArrowRight />
            </Button>
            <Button variant="ghost" size="icon" className="size-8 hover:text-destructive" onClick={onRemove} aria-label={`Remover ${info.title}`}>
              <X />
            </Button>
          </div>
        </div>
      )}

      <div className={cn('min-h-0 flex-1', editing && 'pointer-events-none opacity-70 select-none')}>
        <WidgetBody widget={widget} table={table} />
      </div>
    </section>
  )
}

function WidgetBody({ widget, table }: { widget: Widget; table: boolean }) {
  const period = widget.period ?? 30
  switch (widget.type) {
    case 'tickets_overview':
      return <TicketsOverviewWidget />
    case 'tickets_sla':
      return <TicketsSlaWidget />
    case 'tickets_trend':
      return <TicketsTrendWidget period={period} table={table} />
    case 'tickets_by_category':
      return <TicketsByCategoryWidget period={period} />
    case 'tickets_by_priority':
      return <TicketsByPriorityWidget period={period} />
    case 'recent_tickets':
      return <RecentTicketsWidget />
    case 'my_queue':
      return <MyQueueWidget />
    case 'inventory':
      return <InventoryWidget />
    case 'payables':
      return <PayablesWidget />
    case 'access':
      return <AccessWidget />
    case 'my_access':
      return <MyAccessWidget />
  }
}

function AddWidgetButton({ allowed, widgets, onAdd }: { allowed: (t: WidgetType) => boolean; widgets: Widget[]; onAdd: (t: WidgetType) => void }) {
  const [open, setOpen] = useState(false)
  const available = WIDGET_TYPES.filter(allowed)
  const groups = [...new Set(available.map((t) => WIDGETS[t].group))]
  const full = widgets.length >= 24
  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger asChild>
        <Button variant="outline" className="group" disabled={full} title={full ? 'Limite de 24 widgets por painel' : undefined}>
          <Plus className="transition-transform duration-300 group-hover:rotate-90" /> Adicionar widget
        </Button>
      </PopoverTrigger>
      <PopoverContent align="end" className="max-h-[70vh] w-[min(92vw,560px)] overflow-y-auto p-3">
        {groups.map((g) => (
          <div key={g} className="mb-3 last:mb-0">
            <p className="px-2 pb-1.5 text-xs font-semibold tracking-wide text-muted-foreground uppercase">{g}</p>
            <div className="grid gap-1.5 sm:grid-cols-2">
              {available
                .filter((t) => WIDGETS[t].group === g)
                .map((t) => {
                  const info = WIDGETS[t]
                  const Icon = info.icon
                  const used = widgets.filter((w) => w.type === t).length
                  return (
                    <button
                      key={t}
                      type="button"
                      onClick={() => {
                        onAdd(t)
                        setOpen(false)
                      }}
                      className="group flex items-start gap-3 rounded-xl p-2.5 text-left transition-colors hover:bg-accent"
                    >
                      <span className="flex size-9 shrink-0 items-center justify-center rounded-lg bg-accent text-accent-foreground transition-transform duration-300 group-hover:scale-110 group-hover:-rotate-6">
                        <Icon className={cn('size-4', info.anim)} />
                      </span>
                      <span className="min-w-0">
                        <span className="block text-sm font-medium text-heading">
                          {info.title}
                          {used > 0 && (
                            <span className="ml-2 inline-block rounded-full bg-muted px-1.5 align-middle text-[10px] font-normal whitespace-nowrap text-muted-foreground">
                              no painel
                            </span>
                          )}
                        </span>
                        <span className="block text-xs text-muted-foreground">{info.description}</span>
                      </span>
                    </button>
                  )
                })}
            </div>
          </div>
        ))}
      </PopoverContent>
    </Popover>
  )
}

function DeleteBoard({ onConfirm, disabled }: { onConfirm: () => void; disabled: boolean }) {
  const [open, setOpen] = useState(false)
  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger asChild>
        <Button variant="ghost" className="group text-destructive hover:bg-red-50 hover:text-destructive" disabled={disabled}>
          <Trash2 className="group-hover:animate-wiggle" /> Excluir painel
        </Button>
      </PopoverTrigger>
      <PopoverContent align="end" className="w-64 space-y-3">
        <p className="text-sm">Excluir este painel? Os dados dos módulos não são afetados.</p>
        <div className="flex justify-end gap-2">
          <Button variant="ghost" size="sm" onClick={() => setOpen(false)}>
            Manter
          </Button>
          <Button
            variant="destructive"
            size="sm"
            onClick={() => {
              setOpen(false)
              onConfirm()
            }}
          >
            Excluir
          </Button>
        </div>
      </PopoverContent>
    </Popover>
  )
}
