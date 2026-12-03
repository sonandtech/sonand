import { useState, type ReactNode } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Building2, Check, Loader2, Search, ShieldCheck, Users } from 'lucide-react'
import { toast } from 'sonner'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Skeleton } from '@/components/ui/skeleton'
import { api } from '@/lib/api'
import { ROLE_LABEL, type User } from '@/lib/types'
import { cn } from '@/lib/utils'
import { useDepartments } from '@/modules/setores/api'
import { usePayablesAccess, useSavePayablesAccess, type PayablesAccess } from './api'

const toggle = (ids: number[], id: number) => (ids.includes(id) ? ids.filter((x) => x !== id) : [...ids, id])

/** Admin escolhe quem pode ver Contas a Pagar: pessoas e/ou setores inteiros. */
export function AccessCard() {
  const { data } = usePayablesAccess()
  const { data: users } = useQuery({
    queryKey: ['users', 'active'],
    queryFn: () => api<User[]>('/users', { query: { active_only: true } }),
  })
  const { data: departments } = useDepartments()
  if (!data || !users || !departments) return <Skeleton className="h-64 w-full" />
  return <AccessForm initial={data} users={users.filter((u) => u.role !== 'admin')} departments={departments} />
}

function AccessForm({
  initial,
  users,
  departments,
}: {
  initial: PayablesAccess
  users: User[]
  departments: { id: number; name: string }[]
}) {
  const save = useSavePayablesAccess()
  const [form, setForm] = useState(initial)
  const [q, setQ] = useState('')
  const term = q.trim().toLowerCase()
  const shown = users.filter((u) => !term || u.name.toLowerCase().includes(term) || u.email.toLowerCase().includes(term))
  const dirty = JSON.stringify(form) !== JSON.stringify(initial)

  const submit = () =>
    save.mutate(form, {
      onSuccess: () => toast.success('Acesso a Contas a Pagar atualizado'),
      onError: (e) => toast.error(e.message),
    })

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <ShieldCheck className="size-4 text-primary" /> Quem acessa Contas a Pagar
        </CardTitle>
        <CardDescription>
          Administradores sempre acessam. Libere outras pessoas diretamente ou setores inteiros: quem estiver no setor
          ganha acesso, e quem sair perde.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-5">
        <fieldset className="space-y-2">
          <legend className="flex items-center gap-2 text-sm font-medium">
            <Building2 className="size-4 text-muted-foreground" /> Setores
          </legend>
          <div className="flex flex-wrap gap-2">
            {departments.map((d) => (
              <Chip key={d.id} on={form.department_ids.includes(d.id)} onClick={() => setForm({ ...form, department_ids: toggle(form.department_ids, d.id) })}>
                {d.name}
              </Chip>
            ))}
          </div>
        </fieldset>

        <fieldset className="space-y-2">
          <legend className="flex items-center gap-2 text-sm font-medium">
            <Users className="size-4 text-muted-foreground" /> Pessoas
            <span className="font-normal text-muted-foreground">({form.user_ids.length} liberadas)</span>
          </legend>
          {users.length > 8 && (
            <div className="relative max-w-sm">
              <Search className="absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
              <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Buscar pessoa" className="pl-9" aria-label="Buscar pessoa" />
            </div>
          )}
          <div className="flex max-h-60 flex-wrap gap-2 overflow-y-auto">
            {shown.map((u) => (
              <Chip key={u.id} title={`${u.email} · ${ROLE_LABEL[u.role]}`} on={form.user_ids.includes(u.id)} onClick={() => setForm({ ...form, user_ids: toggle(form.user_ids, u.id) })}>
                {u.name}
                <span className="opacity-70">· {u.email}</span>
              </Chip>
            ))}
            {!shown.length && <p className="text-sm text-muted-foreground">Ninguém encontrado.</p>}
          </div>
        </fieldset>

        <div className="flex justify-end border-t pt-4">
          <Button onClick={submit} disabled={!dirty || save.isPending}>
            {save.isPending && <Loader2 className="animate-spin" />}
            Salvar acesso
          </Button>
        </div>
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
