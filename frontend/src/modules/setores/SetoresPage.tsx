import { useState, type FormEvent, type ReactNode } from 'react'
import { Building2, Check, Eye, Loader2, Plus, Users } from 'lucide-react'
import { toast } from 'sonner'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Skeleton } from '@/components/ui/skeleton'
import { Switch } from '@/components/ui/switch'
import { Textarea } from '@/components/ui/textarea'
import type { User } from '@/lib/types'
import { cn } from '@/lib/utils'
import { useStaffUsers } from '@/modules/tickets/api'
import { useDepartmentsAdmin, useSaveDepartment } from './api'
import type { DepartmentAdmin, DepartmentInput } from './types'

const NEW = 'new' as const
type Selection = number | typeof NEW

const plural = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`
const toggle = (ids: number[], id: number) => (ids.includes(id) ? ids.filter((x) => x !== id) : [...ids, id])

export function SetoresPage() {
  const { data: deps, isLoading } = useDepartmentsAdmin()
  const { data: staff } = useStaffUsers(true)
  const [selected, setSelected] = useState<Selection | null>(null)

  const team = (staff ?? []).filter((u) => u.role === 'ti')
  const current = selected === NEW ? null : (deps?.find((d) => d.id === selected) ?? deps?.[0] ?? null)
  const editing: Selection | null = selected === NEW ? NEW : (current?.id ?? null)

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-3xl font-semibold">Setores</h1>
          <p className="max-w-2xl text-sm text-muted-foreground">
            Cada chamado vai para um setor. A equipe de um setor só vê os chamados dele e dos setores que você liberar.
            Administradores veem todos.
          </p>
        </div>
        <Button onClick={() => setSelected(NEW)}>
          <Plus /> Novo setor
        </Button>
      </div>

      <div className="grid gap-5 lg:grid-cols-[minmax(0,20rem)_minmax(0,1fr)]">
        <nav aria-label="Setores" className="space-y-2">
          {isLoading && Array.from({ length: 3 }).map((_, i) => <Skeleton key={i} className="h-20 w-full" />)}
          {deps?.map((d) => (
            <DepartmentItem key={d.id} d={d} active={editing === d.id} onClick={() => setSelected(d.id)} />
          ))}
        </nav>

        {deps && editing !== null && (
          <Editor
            key={editing}
            department={editing === NEW ? null : current}
            departments={deps}
            team={team}
            onSaved={(id) => setSelected(id)}
          />
        )}
      </div>

      {deps && deps.length > 1 && <AccessMatrix deps={deps} />}
    </div>
  )
}

function DepartmentItem({ d, active, onClick }: { d: DepartmentAdmin; active: boolean; onClick: () => void }) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-current={active ? 'true' : undefined}
      className={cn(
        'group flex w-full items-start gap-3 rounded-xl border bg-card p-3.5 text-left shadow-xs transition-all duration-200',
        'hover:-translate-y-0.5 hover:border-primary/40 hover:shadow-sm',
        active && 'border-primary/60 ring-2 ring-primary/15',
        !d.is_active && 'opacity-60',
      )}
    >
      <span className="flex size-9 shrink-0 items-center justify-center rounded-lg bg-accent text-accent-foreground">
        <Building2 className="size-4 group-hover:animate-hop" />
      </span>
      <span className="min-w-0 flex-1">
        <span className="flex items-center gap-2">
          <span className="truncate font-medium text-heading">{d.name}</span>
          {!d.is_active && <Badge variant="outline">Inativo</Badge>}
        </span>
        <span className="block text-xs text-muted-foreground">
          {plural(d.member_ids.length, 'pessoa', 'pessoas')} · {plural(d.open_tickets, 'chamado aberto', 'chamados abertos')}
        </span>
      </span>
    </button>
  )
}

function Editor({
  department,
  departments,
  team,
  onSaved,
}: {
  department: DepartmentAdmin | null
  departments: DepartmentAdmin[]
  team: User[]
  onSaved: (id: number) => void
}) {
  const save = useSaveDepartment()
  const [form, setForm] = useState<DepartmentInput>(() => ({
    name: department?.name ?? '',
    description: department?.description ?? '',
    email: department?.email ?? '',
    member_ids: department?.member_ids ?? [],
    can_view_ids: department?.can_view_ids ?? [],
    is_active: department?.is_active ?? true,
  }))
  const others = departments.filter((d) => d.id !== department?.id)
  const sameName = (u: User) => team.filter((x) => x.name === u.name).length > 1
  const set = (patch: Partial<DepartmentInput>) => setForm((f) => ({ ...f, ...patch }))

  const submit = (e: FormEvent) => {
    e.preventDefault()
    if (!form.name.trim()) return toast.error('Dê um nome ao setor')
    save.mutate(
      {
        ...form,
        id: department?.id,
        name: form.name.trim(),
        description: form.description?.trim() || null,
        email: form.email?.trim() || null,
      },
      {
        onSuccess: (d) => {
          toast.success(department ? 'Setor atualizado' : `Setor ${d.name} criado`)
          onSaved(d.id)
        },
        onError: (err) => toast.error(err.message),
      },
    )
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base">{department ? `Editar ${department.name}` : 'Novo setor'}</CardTitle>
        <CardDescription>Quem atende os chamados deste setor e quais outros setores ele pode ver.</CardDescription>
      </CardHeader>
      <CardContent>
        <form onSubmit={submit} className="space-y-5">
          <div className="grid gap-4 sm:grid-cols-[minmax(0,1fr)_auto]">
            <div className="space-y-2">
              <Label htmlFor="dep-name">Nome</Label>
              <Input id="dep-name" value={form.name} maxLength={80} onChange={(e) => set({ name: e.target.value })} placeholder="Ex.: RH, Manutenção, Financeiro" />
            </div>
            {department && (
              <div className="space-y-2">
                <Label htmlFor="dep-active">Recebe chamados</Label>
                <div className="flex h-10 items-center">
                  <Switch id="dep-active" checked={form.is_active} onCheckedChange={(v) => set({ is_active: v })} />
                </div>
              </div>
            )}
          </div>
          <div className="space-y-2">
            <Label htmlFor="dep-desc">Descrição</Label>
            <Textarea
              id="dep-desc"
              rows={2}
              maxLength={200}
              value={form.description ?? ''}
              onChange={(e) => set({ description: e.target.value })}
              placeholder="Aparece para quem abre o chamado (opcional)"
            />
          </div>

          <div className="space-y-2">
            <Label htmlFor="dep-email">E-mail do setor</Label>
            <Input
              id="dep-email"
              type="email"
              value={form.email ?? ''}
              onChange={(e) => set({ email: e.target.value })}
              placeholder="Ex.: rh@suaempresa.com.br (opcional)"
            />
            <p className="text-xs text-muted-foreground">E-mails enviados para este endereço viram chamados deste setor (veja Chamados por e-mail).</p>
          </div>

          <fieldset className="space-y-2">
            <legend className="flex items-center gap-2 text-sm font-medium">
              <Users className="size-4 text-muted-foreground" /> Equipe do setor
            </legend>
            {team.length ? (
              <div className="flex flex-wrap gap-2">
                {team.map((u) => (
                  <Chip
                    key={u.id}
                    title={u.email}
                    on={form.member_ids.includes(u.id)}
                    onClick={() => set({ member_ids: toggle(form.member_ids, u.id) })}
                  >
                    {u.name}
                    {sameName(u) && <span className="opacity-70">· {u.email}</span>}
                  </Chip>
                ))}
              </div>
            ) : (
              <p className="text-sm text-muted-foreground">Ninguém com perfil TI ainda. Convide em Usuários.</p>
            )}
            <p className="text-xs text-muted-foreground">Pessoas com perfil TI. Uma pessoa pode estar em mais de um setor.</p>
          </fieldset>

          {others.length > 0 && (
            <fieldset className="space-y-2">
              <legend className="flex items-center gap-2 text-sm font-medium">
                <Eye className="size-4 text-muted-foreground" /> Também vê chamados de
              </legend>
              <div className="flex flex-wrap gap-2">
                {others.map((d) => (
                  <Chip key={d.id} on={form.can_view_ids.includes(d.id)} onClick={() => set({ can_view_ids: toggle(form.can_view_ids, d.id) })}>
                    {d.name}
                  </Chip>
                ))}
              </div>
              <p className="text-xs text-muted-foreground">A equipe passa a ver e atender esses chamados. O acesso é de mão única.</p>
            </fieldset>
          )}

          <div className="flex justify-end border-t pt-4">
            <Button type="submit" disabled={save.isPending}>
              {save.isPending && <Loader2 className="animate-spin" />}
              {department ? 'Salvar' : 'Criar setor'}
            </Button>
          </div>
        </form>
      </CardContent>
    </Card>
  )
}

function Chip({ on, onClick, title, children }: { on: boolean; onClick: () => void; title?: string; children: ReactNode }) {
  return (
    <button
      type="button"
      aria-pressed={on}
      onClick={onClick}
      title={title}
      className={cn(
        'inline-flex h-8 items-center gap-1.5 rounded-full border px-3 text-sm transition-all duration-150 active:scale-95',
        on ? 'border-primary bg-primary text-primary-foreground' : 'bg-background hover:border-primary/40 hover:bg-accent/50',
      )}
    >
      {on && <Check className="size-3.5 animate-pop" />}
      {children}
    </button>
  )
}

/** Quem vê o quê: linha = setor que vê, coluna = setor cujos chamados são vistos. */
function AccessMatrix({ deps }: { deps: DepartmentAdmin[] }) {
  const save = useSaveDepartment()
  const flip = (viewer: DepartmentAdmin, target: DepartmentAdmin) => {
    const on = viewer.can_view_ids.includes(target.id)
    save.mutate(
      { id: viewer.id, can_view_ids: toggle(viewer.can_view_ids, target.id) },
      {
        onSuccess: () => toast.success(on ? `${viewer.name} não vê mais ${target.name}` : `${viewer.name} agora vê ${target.name}`),
        onError: (e) => toast.error(e.message),
      },
    )
  }
  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base">Quem vê o quê</CardTitle>
        <CardDescription>Clique para liberar ou retirar. Cada linha é a equipe; cada coluna, os chamados que ela enxerga.</CardDescription>
      </CardHeader>
      <CardContent className="overflow-x-auto">
        <table className="text-sm">
          <thead>
            <tr>
              <th className="p-2 text-left text-xs font-medium text-muted-foreground">Equipe ↓ · Chamados de →</th>
              {deps.map((t) => (
                <th key={t.id} scope="col" className="min-w-20 p-2 text-center text-xs font-medium text-heading">
                  {t.name}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {deps.map((v) => (
              <tr key={v.id} className="border-t">
                <th scope="row" className="p-2 text-left font-medium text-heading">
                  {v.name}
                </th>
                {deps.map((t) => {
                  if (t.id === v.id)
                    return (
                      <td key={t.id} className="p-2 text-center">
                        <span className="inline-flex size-8 items-center justify-center rounded-lg bg-muted text-muted-foreground" title="O próprio setor">
                          <Check className="size-4" />
                        </span>
                      </td>
                    )
                  const on = v.can_view_ids.includes(t.id)
                  return (
                    <td key={t.id} className="p-2 text-center">
                      <button
                        type="button"
                        aria-pressed={on}
                        aria-label={`${v.name} vê chamados de ${t.name}`}
                        disabled={save.isPending}
                        onClick={() => flip(v, t)}
                        className={cn(
                          'inline-flex size-8 items-center justify-center rounded-lg border transition-all duration-150 active:scale-90',
                          on ? 'border-primary bg-primary text-primary-foreground' : 'bg-background hover:border-primary/50 hover:bg-accent/50',
                        )}
                      >
                        {on && <Eye className="size-4 animate-pop" />}
                      </button>
                    </td>
                  )
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </CardContent>
    </Card>
  )
}
