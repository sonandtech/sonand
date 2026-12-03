import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Skeleton } from '@/components/ui/skeleton'
import { Switch } from '@/components/ui/switch'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { api } from '@/lib/api'
import { useCurrentUser } from '@/lib/auth'
import { formatDateTime } from '@/lib/format'
import { ROLE_LABEL, type Role, type User } from '@/lib/types'

export function UsersPage() {
  const me = useCurrentUser()
  const qc = useQueryClient()
  const { data: users, isLoading } = useQuery({ queryKey: ['users', 'all'], queryFn: () => api<User[]>('/users') })
  const update = useMutation({
    mutationFn: ({ id, ...data }: { id: number; role?: Role; is_active?: boolean }) =>
      api<User>(`/users/${id}`, { method: 'PATCH', json: data }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['users'] })
      toast.success('Usuário atualizado')
    },
    onError: (e) => toast.error(e.message),
  })

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Usuários</h1>
        <p className="text-sm text-muted-foreground">
          Perfis de acesso. Com login Microsoft, os usuários aparecem aqui após o primeiro acesso.
        </p>
      </div>
      <div className="rounded-xl border bg-card shadow-xs">
        <Table>
          <TableHeader>
            <TableRow className="hover:bg-transparent">
              <TableHead>Nome</TableHead>
              <TableHead>Perfil</TableHead>
              <TableHead>Ativo</TableHead>
              <TableHead className="text-right">Cadastrado em</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {isLoading && (
              <TableRow>
                <TableCell colSpan={4}>
                  <Skeleton className="h-5 w-full" />
                </TableCell>
              </TableRow>
            )}
            {users?.map((u) => {
              const self = u.id === me.id
              return (
                <TableRow key={u.id}>
                  <TableCell>
                    <div className="font-medium">{u.name}</div>
                    <div className="text-xs text-muted-foreground">{u.email}</div>
                  </TableCell>
                  <TableCell className="w-48">
                    <Select
                      value={u.role}
                      disabled={self || update.isPending}
                      onValueChange={(v) => update.mutate({ id: u.id, role: v as Role })}
                    >
                      <SelectTrigger aria-label={`Perfil de ${u.name}`}>
                        <SelectValue />
                      </SelectTrigger>
                      <SelectContent>
                        {(Object.keys(ROLE_LABEL) as Role[]).map((r) => (
                          <SelectItem key={r} value={r}>
                            {ROLE_LABEL[r]}
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                  </TableCell>
                  <TableCell>
                    <Switch
                      checked={u.is_active}
                      disabled={self || update.isPending}
                      onCheckedChange={(v) => update.mutate({ id: u.id, is_active: v })}
                      aria-label={`Ativar ${u.name}`}
                    />
                  </TableCell>
                  <TableCell className="text-right text-muted-foreground">{formatDateTime(u.created_at)}</TableCell>
                </TableRow>
              )
            })}
          </TableBody>
        </Table>
      </div>
    </div>
  )
}
