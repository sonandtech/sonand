import { useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { AlertTriangle, CheckCircle2, CornerDownRight, FlaskConical, Inbox, Loader2, Mail, MinusCircle, RefreshCw } from 'lucide-react'
import { toast } from 'sonner'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Skeleton } from '@/components/ui/skeleton'
import { Switch } from '@/components/ui/switch'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { formatDateTime, formatRelative } from '@/lib/format'
import { useDepartments } from '@/modules/setores/api'
import { useMailLog, useMailSettings, useMailSync, useSaveMailSettings } from '@/modules/tickets/api'
import type { InboundEmail, MailSettings } from '@/modules/tickets/types'

const AUTO = '__auto__'

const OUTCOME: Record<InboundEmail['outcome'], { label: string; icon: typeof CheckCircle2; className: string }> = {
  created: { label: 'Chamado novo', icon: CheckCircle2, className: 'border-emerald-200 bg-emerald-50 text-emerald-700' },
  replied: { label: 'Resposta', icon: CornerDownRight, className: 'border-sky-200 bg-sky-50 text-sky-700' },
  ignored: { label: 'Ignorado', icon: MinusCircle, className: 'bg-muted text-muted-foreground' },
}

export function MailIntakePage() {
  const { data: settings } = useMailSettings()
  return (
    <div className="max-w-5xl space-y-5">
      <div>
        <h1 className="text-3xl font-semibold">Chamados por e-mail</h1>
        <p className="max-w-3xl text-sm text-muted-foreground">
          Quem é usuário da empresa pode abrir um chamado mandando um e-mail para a caixa abaixo. Respostas aos e-mails do
          chamado (com o código no assunto, ex. [SON-0042]) entram na conversa dele.
        </p>
      </div>
      {settings ? <SettingsCard settings={settings} /> : <Skeleton className="h-56 w-full" />}
      <LogCard />
    </div>
  )
}

function SettingsCard({ settings }: { settings: MailSettings }) {
  const save = useSaveMailSettings()
  const sync = useMailSync()
  const { data: departments } = useDepartments()
  const [mailbox, setMailbox] = useState(settings.mailbox ?? '')
  const [enabled, setEnabled] = useState(settings.enabled)
  const [dept, setDept] = useState(settings.default_department_id ? String(settings.default_department_id) : AUTO)
  const simulated = settings.integration === 'simulated'

  const submit = (e: FormEvent) => {
    e.preventDefault()
    save.mutate(
      { mailbox: mailbox.trim() || null, enabled, default_department_id: dept === AUTO ? null : Number(dept) },
      {
        onSuccess: (s) => {
          setEnabled(s.enabled)
          toast.success(s.enabled ? 'Caixa ativada' : 'Configuração salva')
        },
        onError: (err) => toast.error(err.message),
      },
    )
  }

  const runSync = () =>
    sync.mutate(undefined, {
      onSuccess: (r) => {
        if (r.error) return toast.error(r.error)
        const parts = [
          r.created && `${r.created} chamado(s) novo(s)`,
          r.replied && `${r.replied} resposta(s)`,
          r.ignored && `${r.ignored} ignorado(s)`,
        ].filter(Boolean)
        toast.success(parts.length ? parts.join(' · ') : 'Nenhum e-mail novo')
      },
      onError: (e) => toast.error(e.message),
    })

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Mail className="size-4 text-primary" /> Caixa de chamados
        </CardTitle>
        <CardDescription>
          Uma caixa do Microsoft 365 da empresa (ex.: chamados@suaempresa.com.br). A Sonand lê os e-mails novos a cada
          poucos minutos.
          {!simulated && !settings.microsoft_linked && ' Falta vincular o diretório Microsoft da empresa — fale com a Sonand.'}
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-5">
        {simulated && (
          <div className="flex items-start gap-2 rounded-lg border border-sky-200 bg-sky-50 p-3 text-sm text-sky-900">
            <FlaskConical className="mt-0.5 size-4 shrink-0" />
            <span>
              <strong>Modo simulado.</strong> “Ler agora” traz e-mails de exemplo: um de um funcionário (vira chamado) e um
              de fora (ignorado).
            </span>
          </div>
        )}
        <form onSubmit={submit} className="grid gap-4 md:grid-cols-[minmax(0,1fr)_minmax(0,14rem)_auto] md:items-end">
          <div className="space-y-2">
            <Label htmlFor="mailbox">Endereço da caixa</Label>
            <Input id="mailbox" type="email" value={mailbox} onChange={(e) => setMailbox(e.target.value)} placeholder="chamados@suaempresa.com.br" />
          </div>
          <div className="space-y-2">
            <Label htmlFor="default-dept">Setor padrão</Label>
            <Select value={dept} onValueChange={setDept}>
              <SelectTrigger id="default-dept">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value={AUTO}>Primeiro setor ativo</SelectItem>
                {departments?.map((d) => (
                  <SelectItem key={d.id} value={String(d.id)}>
                    {d.name}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <div className="flex items-center gap-3">
            <div className="flex h-10 items-center gap-2">
              <Switch id="mail-enabled" checked={enabled} onCheckedChange={setEnabled} />
              <Label htmlFor="mail-enabled">Ativa</Label>
            </div>
            <Button type="submit" disabled={save.isPending}>
              {save.isPending && <Loader2 className="animate-spin" />}
              Salvar
            </Button>
          </div>
        </form>
        <p className="text-xs text-muted-foreground">
          E-mails enviados ao endereço de um setor (definido em Administração › Setores) vão direto para ele; os demais
          caem no setor padrão. Remetentes que não são usuários ativos são ignorados.
        </p>

        <div className="flex flex-wrap items-center justify-between gap-3 border-t pt-4">
          <div className="text-sm">
            {settings.last_sync_error ? (
              <span className="inline-flex items-center gap-1.5 text-destructive">
                <AlertTriangle className="size-4" /> {settings.last_sync_error}
              </span>
            ) : settings.last_sync_at ? (
              <span className="text-muted-foreground" title={formatDateTime(settings.last_sync_at)}>
                Última leitura {formatRelative(settings.last_sync_at)}
              </span>
            ) : (
              <span className="text-muted-foreground">A caixa ainda não foi lida.</span>
            )}
          </div>
          <Button variant="outline" onClick={runSync} disabled={sync.isPending}>
            {sync.isPending ? <Loader2 className="animate-spin" /> : <RefreshCw />} Ler agora
          </Button>
        </div>
      </CardContent>
    </Card>
  )
}

function LogCard() {
  const { data, isLoading } = useMailLog()
  return (
    <Card className="gap-0 pb-0">
      <CardHeader className="pb-4">
        <CardTitle>E-mails recebidos</CardTitle>
        <CardDescription>Os 50 mais recentes e o que aconteceu com cada um.</CardDescription>
      </CardHeader>
      <Table>
        <TableHeader>
          <TableRow className="hover:bg-transparent">
            <TableHead className="pl-6">Recebido</TableHead>
            <TableHead>De / assunto</TableHead>
            <TableHead>Resultado</TableHead>
            <TableHead className="pr-6">Chamado</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {isLoading && (
            <TableRow>
              <TableCell colSpan={4} className="px-6">
                <Skeleton className="h-5 w-full" />
              </TableCell>
            </TableRow>
          )}
          {data?.length === 0 && (
            <TableRow className="hover:bg-transparent">
              <TableCell colSpan={4} className="py-10 text-center text-sm text-muted-foreground">
                <Inbox className="mx-auto mb-2 size-6 opacity-60" />
                Nenhum e-mail lido ainda.
              </TableCell>
            </TableRow>
          )}
          {data?.map((e) => {
            const o = OUTCOME[e.outcome]
            return (
              <TableRow key={e.id}>
                <TableCell className="pl-6 whitespace-nowrap text-muted-foreground" title={formatDateTime(e.received_at)}>
                  {formatRelative(e.received_at)}
                </TableCell>
                <TableCell className="max-w-sm whitespace-normal">
                  <div className="truncate text-sm font-medium">{e.subject || '(sem assunto)'}</div>
                  <div className="truncate text-xs text-muted-foreground">{e.from_email ?? '—'}</div>
                </TableCell>
                <TableCell className="whitespace-normal">
                  <Badge variant="outline" className={o.className}>
                    <o.icon className="size-3" /> {o.label}
                  </Badge>
                  {e.detail && e.outcome === 'ignored' && <div className="mt-1 text-xs text-muted-foreground">{e.detail}</div>}
                </TableCell>
                <TableCell className="pr-6">
                  {e.ticket ? (
                    <Link to={`/tickets/${e.ticket.id}`} className="font-mono text-xs text-primary hover:underline">
                      {e.ticket.code}
                    </Link>
                  ) : (
                    <span className="text-muted-foreground">—</span>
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
