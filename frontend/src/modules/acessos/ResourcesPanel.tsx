import { useState, type FormEvent } from 'react'
import { Loader2, Plus, X } from 'lucide-react'
import { toast } from 'sonner'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { cn } from '@/lib/utils'
import { useResources, useSaveResource } from './api'
import { EXTERNAL_ID_LABEL, KIND_ICON, KIND_LABEL } from './labels'
import type { Resource, ResourceKind } from './types'

function ResourceForm({ resource, onDone }: { resource?: Resource; onDone: () => void }) {
  const save = useSaveResource(resource?.id)
  const [kind, setKind] = useState<ResourceKind>(resource?.kind ?? 'door')
  const [name, setName] = useState(resource?.name ?? '')
  const [description, setDescription] = useState(resource?.description ?? '')
  const [externalId, setExternalId] = useState(resource?.external_id ?? '')
  const [url, setUrl] = useState(resource?.device_url ?? '')
  const [login, setLogin] = useState(resource?.device_login ?? '')
  const [password, setPassword] = useState('')
  const door = kind === 'door'

  const submit = (e: FormEvent) => {
    e.preventDefault()
    save.mutate(
      {
        ...(resource ? {} : { kind }),
        name: name.trim(),
        description: description.trim() || null,
        external_id: externalId.trim() || null,
        ...(door
          ? { device_url: url.trim() || null, device_login: login.trim() || null, ...(password ? { device_password: password } : {}) }
          : {}),
      },
      {
        onSuccess: () => {
          toast.success(resource ? 'Recurso atualizado' : 'Recurso cadastrado')
          onDone()
        },
        onError: (err) => toast.error(err.message),
      },
    )
  }

  return (
    <form onSubmit={submit} className="grid gap-4 sm:grid-cols-2">
      {!resource && (
        <div className="space-y-1.5">
          <Label>Tipo</Label>
          <Select value={kind} onValueChange={(v) => setKind(v as ResourceKind)}>
            <SelectTrigger aria-label="Tipo" className="w-full">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              {(Object.keys(KIND_LABEL) as ResourceKind[]).map((k) => (
                <SelectItem key={k} value={k}>
                  {KIND_LABEL[k]}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
      )}
      <div className="space-y-1.5">
        <Label htmlFor="res-name">Nome</Label>
        <Input
          id="res-name"
          value={name}
          onChange={(e) => setName(e.target.value)}
          required
          maxLength={200}
          placeholder={door ? 'Recepção, Sala de servidores…' : 'Financeiro (SharePoint), ERP…'}
        />
      </div>
      <div className="space-y-1.5">
        <Label htmlFor="res-ext">{EXTERNAL_ID_LABEL[kind]}</Label>
        <Input id="res-ext" value={externalId} onChange={(e) => setExternalId(e.target.value)} maxLength={100} inputMode={door ? 'numeric' : undefined} />
      </div>
      <div className="space-y-1.5">
        <Label htmlFor="res-desc">Descrição</Label>
        <Input id="res-desc" value={description} onChange={(e) => setDescription(e.target.value)} maxLength={2000} />
      </div>
      {door && (
        <>
          <div className="space-y-1.5">
            <Label htmlFor="res-url">Endereço do equipamento</Label>
            <Input id="res-url" value={url} onChange={(e) => setUrl(e.target.value)} placeholder="http://192.168.0.50" />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div className="space-y-1.5">
              <Label htmlFor="res-login">Login</Label>
              <Input id="res-login" value={login} onChange={(e) => setLogin(e.target.value)} autoComplete="off" />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="res-pass">Senha</Label>
              <Input
                id="res-pass"
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                autoComplete="new-password"
                placeholder={resource?.has_device_password ? '•••••• (manter)' : ''}
              />
            </div>
          </div>
        </>
      )}
      <div className="flex gap-2 sm:col-span-2">
        <Button type="submit" disabled={save.isPending}>
          {save.isPending && <Loader2 className="animate-spin" />}
          {resource ? 'Salvar' : 'Cadastrar recurso'}
        </Button>
        <Button type="button" variant="ghost" onClick={onDone}>
          Cancelar
        </Button>
      </div>
    </form>
  )
}

export function ResourcesPanel({ admin }: { admin: boolean }) {
  const [showInactive, setShowInactive] = useState(false)
  const { data: resources } = useResources(showInactive)
  const [editing, setEditing] = useState<Resource | 'new' | null>(null)
  const toggle = useSaveResource()

  return (
    <div className="space-y-4">
      {admin && (
        <div className="flex flex-wrap items-center justify-between gap-2">
          <Button variant="link" className="px-0" onClick={() => setShowInactive((v) => !v)}>
            {showInactive ? 'Ocultar desativados' : 'Mostrar desativados'}
          </Button>
          <Button onClick={() => setEditing(editing ? null : 'new')} variant={editing ? 'outline' : 'default'}>
            {editing ? <X /> : <Plus />} {editing ? 'Cancelar' : 'Novo recurso'}
          </Button>
        </div>
      )}
      {editing && (
        <Card>
          <CardHeader>
            <CardTitle>{editing === 'new' ? 'Novo recurso' : `Editar ${editing.name}`}</CardTitle>
            <CardDescription>
              Portas usam a API do equipamento Control iD; grupos e licenças usam o Microsoft 365 da empresa.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <ResourceForm resource={editing === 'new' ? undefined : editing} onDone={() => setEditing(null)} />
          </CardContent>
        </Card>
      )}
      <div className="overflow-hidden rounded-xl border bg-card">
        {!resources?.length ? (
          <p className="py-12 text-center text-sm text-muted-foreground">
            Nenhum recurso cadastrado{admin ? ' — comece por “Novo recurso”.' : '. Peça a um admin para cadastrar.'}
          </p>
        ) : (
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Recurso</TableHead>
                <TableHead>Tipo</TableHead>
                <TableHead>Integração</TableHead>
                <TableHead className="text-right">Pessoas com acesso</TableHead>
                {admin && <TableHead />}
              </TableRow>
            </TableHeader>
            <TableBody>
              {resources.map((r) => {
                const Icon = KIND_ICON[r.kind]
                const configured = r.kind === 'door' ? !!(r.external_id && r.device_url && r.has_device_password) : !!r.external_id
                return (
                  <TableRow key={r.id} className={cn(!r.is_active && 'opacity-60')}>
                    <TableCell>
                      <div className="flex items-center gap-2 font-medium">
                        <Icon className="size-4 text-primary" /> {r.name}
                        {!r.is_active && <Badge variant="outline">Desativado</Badge>}
                      </div>
                      {r.description && <div className="text-xs text-muted-foreground">{r.description}</div>}
                    </TableCell>
                    <TableCell className="text-muted-foreground">{KIND_LABEL[r.kind]}</TableCell>
                    <TableCell>
                      {configured ? (
                        <span className="text-sm text-emerald-700">Configurada</span>
                      ) : (
                        <span className="text-sm text-amber-700">Incompleta</span>
                      )}
                    </TableCell>
                    <TableCell className="text-right tabular-nums">{r.active_grants}</TableCell>
                    {admin && (
                      <TableCell className="text-right whitespace-nowrap">
                        <Button size="sm" variant="ghost" onClick={() => setEditing(r)}>
                          Editar
                        </Button>
                        <Button
                          size="sm"
                          variant="ghost"
                          disabled={toggle.isPending}
                          onClick={() =>
                            toggle.mutate(
                              { id: r.id, is_active: !r.is_active },
                              { onError: (e) => toast.error(e.message) },
                            )
                          }
                        >
                          {r.is_active ? 'Desativar' : 'Reativar'}
                        </Button>
                      </TableCell>
                    )}
                  </TableRow>
                )
              })}
            </TableBody>
          </Table>
        )}
      </div>
    </div>
  )
}
