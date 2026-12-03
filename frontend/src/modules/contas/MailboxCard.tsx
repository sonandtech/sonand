import { useState, type FormEvent } from 'react'
import { Loader2, Mail } from 'lucide-react'
import { toast } from 'sonner'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Switch } from '@/components/ui/switch'
import { formatDateTime } from '@/lib/format'
import { useSaveSettings } from './api'
import type { PayablesSettings } from './types'

export function MailboxCard({ settings, admin }: { settings: PayablesSettings; admin: boolean }) {
  const save = useSaveSettings()
  const [mailbox, setMailbox] = useState(settings.mailbox ?? '')
  const [enabled, setEnabled] = useState(settings.enabled)

  const submit = (e: FormEvent) => {
    e.preventDefault()
    save.mutate(
      { mailbox: mailbox.trim() || null, enabled },
      { onSuccess: () => toast.success('Caixa de e-mail salva'), onError: (err) => toast.error(err.message) },
    )
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Mail className="size-4 text-primary" /> Caixa de e-mail de contas
        </CardTitle>
        <CardDescription>
          A Sonand lê os e-mails dessa caixa (Microsoft 365) e importa boletos e faturas em PDF.
          {settings.integration === 'live' && !settings.microsoft_linked && ' Falta vincular o diretório Microsoft da empresa — fale com a Sonand.'}
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {admin ? (
          <form onSubmit={submit} className="flex flex-wrap items-end gap-3">
            <div className="min-w-64 flex-1 space-y-1.5">
              <Label htmlFor="mailbox">Endereço</Label>
              <Input id="mailbox" type="email" value={mailbox} onChange={(e) => setMailbox(e.target.value)} placeholder="financeiro@suaempresa.com.br" />
            </div>
            <div className="flex items-center gap-2 pb-2">
              <Switch id="mb-enabled" checked={enabled} onCheckedChange={setEnabled} disabled={!mailbox.trim()} />
              <Label htmlFor="mb-enabled" className="font-normal">
                Ler automaticamente
              </Label>
            </div>
            <Button type="submit" disabled={save.isPending}>
              {save.isPending && <Loader2 className="animate-spin" />} Salvar
            </Button>
          </form>
        ) : (
          <p className="text-sm">{settings.mailbox ?? 'Nenhuma caixa configurada (o admin configura).'}</p>
        )}
        <p className="text-xs text-muted-foreground">
          {settings.last_sync_at
            ? `Última leitura: ${formatDateTime(settings.last_sync_at)} · ${settings.last_sync_imported} conta(s) importada(s)`
            : 'Ainda não lida.'}
          {settings.last_sync_error && <span className="block text-red-700">Erro: {settings.last_sync_error}</span>}
        </p>
      </CardContent>
    </Card>
  )
}
