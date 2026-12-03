import { useState, type FormEvent } from 'react'
import { BookOpen, Check, Copy, KeyRound, Loader2, Plus, ShieldAlert } from 'lucide-react'
import { toast } from 'sonner'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Skeleton } from '@/components/ui/skeleton'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { formatDateTime, formatRelative } from '@/lib/format'
import { useApiKeys, useCreateApiKey, useRevokeApiKey } from './api'
import type { ApiKey, ApiKeyCreated, KeyScope } from './types'

const NEVER = 'never'
const VALIDITY = [
  { value: NEVER, label: 'Não expira' },
  { value: '30', label: '30 dias' },
  { value: '90', label: '90 dias' },
  { value: '365', label: '1 ano' },
]

export function IntegrationsPage() {
  const [created, setCreated] = useState<ApiKeyCreated | null>(null)
  const base = `${window.location.origin}/api`
  return (
    <div className="max-w-5xl space-y-5">
      <div>
        <h1 className="text-3xl font-semibold">Integrações (API)</h1>
        <p className="max-w-3xl text-sm text-muted-foreground">
          Outros sistemas (monitoramento, RH, automações) podem abrir e acompanhar chamados pela API da Sonand usando uma
          chave. A chave age em seu nome, como administrador.
        </p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <BookOpen className="size-4 text-primary" /> Como usar
          </CardTitle>
          <CardDescription>Endereço da API desta empresa e documentação com todas as rotas.</CardDescription>
        </CardHeader>
        <CardContent className="space-y-3 text-sm">
          <CopyLine value={base} />
          <pre className="overflow-x-auto rounded-lg bg-muted p-3 font-mono text-xs leading-relaxed">
            {`curl ${base}/tickets \\\n  -H "Authorization: Bearer snd_SUA_CHAVE" \\\n  -F title="Servidor sem espaço" -F description="Disco em 95%" \\\n  -F category=technical_issue -F priority=high -F department_id=1 \\\n  -F requester_email=pessoa@suaempresa.com.br`}
          </pre>
          <div className="flex flex-wrap gap-2">
            <Button variant="outline" size="sm" asChild>
              <a href="/api/docs" target="_blank" rel="noreferrer">
                Documentação interativa
              </a>
            </Button>
            <Button variant="outline" size="sm" asChild>
              <a href="/api/redoc" target="_blank" rel="noreferrer">
                Referência (ReDoc)
              </a>
            </Button>
            <Button variant="outline" size="sm" asChild>
              <a href="/api/openapi.json" target="_blank" rel="noreferrer">
                OpenAPI (JSON)
              </a>
            </Button>
          </div>
        </CardContent>
      </Card>

      <NewKeyCard onCreated={setCreated} />
      {created && <CreatedKey created={created} onDone={() => setCreated(null)} />}
      <KeysTable />
    </div>
  )
}

function CopyLine({ value }: { value: string }) {
  const [copied, setCopied] = useState(false)
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(value)
      setCopied(true)
      setTimeout(() => setCopied(false), 1500)
    } catch {
      toast.error('Não foi possível copiar; selecione o texto e copie manualmente.')
    }
  }
  return (
    <div className="flex items-center gap-2">
      <code className="min-w-0 flex-1 truncate rounded-md border bg-card px-3 py-2 font-mono text-xs">{value}</code>
      <Button type="button" variant="outline" size="icon" onClick={copy} aria-label="Copiar">
        {copied ? <Check /> : <Copy />}
      </Button>
    </div>
  )
}

function NewKeyCard({ onCreated }: { onCreated: (k: ApiKeyCreated) => void }) {
  const create = useCreateApiKey()
  const [name, setName] = useState('')
  const [scope, setScope] = useState<KeyScope>('write')
  const [validity, setValidity] = useState(NEVER)

  const submit = (e: FormEvent) => {
    e.preventDefault()
    create.mutate(
      { name, scope, expires_in_days: validity === NEVER ? null : Number(validity) },
      {
        onSuccess: (k) => {
          setName('')
          onCreated(k)
        },
        onError: (err) => toast.error(err.message),
      },
    )
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <KeyRound className="size-4 text-primary" /> Nova chave
        </CardTitle>
        <CardDescription>Uma chave por sistema: se um deles vazar, você revoga só aquela.</CardDescription>
      </CardHeader>
      <CardContent>
        <form onSubmit={submit} className="grid gap-4 md:grid-cols-[minmax(0,1fr)_12rem_10rem_auto] md:items-end">
          <div className="space-y-2">
            <Label htmlFor="key-name">Nome</Label>
            <Input id="key-name" value={name} onChange={(e) => setName(e.target.value)} placeholder="Ex.: Zabbix" maxLength={80} required />
          </div>
          <div className="space-y-2">
            <Label htmlFor="key-scope">Permissão</Label>
            <Select value={scope} onValueChange={(v) => setScope(v as KeyScope)}>
              <SelectTrigger id="key-scope">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="write">Ler e alterar</SelectItem>
                <SelectItem value="read">Somente leitura</SelectItem>
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-2">
            <Label htmlFor="key-validity">Validade</Label>
            <Select value={validity} onValueChange={setValidity}>
              <SelectTrigger id="key-validity">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {VALIDITY.map((v) => (
                  <SelectItem key={v.value} value={v.value}>
                    {v.label}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <Button type="submit" disabled={create.isPending || !name.trim()}>
            {create.isPending ? <Loader2 className="animate-spin" /> : <Plus />} Criar chave
          </Button>
        </form>
      </CardContent>
    </Card>
  )
}

function CreatedKey({ created, onDone }: { created: ApiKeyCreated; onDone: () => void }) {
  return (
    <Card className="border-primary/40 bg-primary/5">
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <ShieldAlert className="size-4 text-primary" /> Copie a chave “{created.name}” agora
        </CardTitle>
        <CardDescription>
          Ela não será mostrada de novo. Guarde no cofre de senhas ou na configuração do sistema que vai usá-la.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-3">
        <CopyLine value={created.key} />
        <Button variant="outline" size="sm" onClick={onDone}>
          Já copiei
        </Button>
      </CardContent>
    </Card>
  )
}

function KeysTable() {
  const { data, isLoading } = useApiKeys()
  const revoke = useRevokeApiKey()

  const onRevoke = (k: ApiKey) => {
    if (!window.confirm(`Revogar a chave “${k.name}”? Os sistemas que a usam param de funcionar na hora.`)) return
    revoke.mutate(k.id, {
      onSuccess: () => toast.success('Chave revogada'),
      onError: (e) => toast.error(e.message),
    })
  }

  return (
    <Card className="gap-0 pb-0">
      <CardHeader className="pb-4">
        <CardTitle>Chaves</CardTitle>
        <CardDescription>Quem criou, quando foi usada pela última vez e se ainda vale.</CardDescription>
      </CardHeader>
      <Table>
        <TableHeader>
          <TableRow className="hover:bg-transparent">
            <TableHead className="pl-6">Nome</TableHead>
            <TableHead>Permissão</TableHead>
            <TableHead>Último uso</TableHead>
            <TableHead>Situação</TableHead>
            <TableHead className="pr-6 text-right" />
          </TableRow>
        </TableHeader>
        <TableBody>
          {isLoading && (
            <TableRow>
              <TableCell colSpan={5} className="px-6">
                <Skeleton className="h-5 w-full" />
              </TableCell>
            </TableRow>
          )}
          {data?.length === 0 && (
            <TableRow className="hover:bg-transparent">
              <TableCell colSpan={5} className="py-10 text-center text-sm text-muted-foreground">
                Nenhuma chave criada.
              </TableCell>
            </TableRow>
          )}
          {data?.map((k) => {
            const state = keyState(k)
            return (
              <TableRow key={k.id} className={state.active ? undefined : 'text-muted-foreground'}>
                <TableCell className="pl-6">
                  <div className="font-medium">{k.name}</div>
                  <div className="font-mono text-xs text-muted-foreground">
                    {k.prefix}… · {k.created_by.name}, {formatRelative(k.created_at)}
                  </div>
                </TableCell>
                <TableCell>{k.scope === 'write' ? 'Ler e alterar' : 'Somente leitura'}</TableCell>
                <TableCell className="whitespace-nowrap" title={formatDateTime(k.last_used_at)}>
                  {k.last_used_at ? formatRelative(k.last_used_at) : 'Nunca'}
                </TableCell>
                <TableCell>
                  <Badge variant="outline" className={state.className}>
                    {state.label}
                  </Badge>
                </TableCell>
                <TableCell className="pr-6 text-right">
                  {!k.revoked_at && (
                    <Button variant="ghost" size="sm" className="text-destructive" onClick={() => onRevoke(k)} disabled={revoke.isPending}>
                      Revogar
                    </Button>
                  )}
                </TableCell>
              </TableRow>
            )
          })}
        </TableBody>
      </Table>
    </Card>
  )
}

function keyState(k: ApiKey) {
  if (k.revoked_at) return { active: false, label: 'Revogada', className: 'bg-muted text-muted-foreground' }
  if (k.expires_at && new Date(k.expires_at) <= new Date())
    return { active: false, label: 'Expirada', className: 'bg-muted text-muted-foreground' }
  return {
    active: true,
    label: k.expires_at ? `Ativa até ${new Date(k.expires_at).toLocaleDateString('pt-BR')}` : 'Ativa',
    className: 'border-emerald-200 bg-emerald-50 text-emerald-700',
  }
}
