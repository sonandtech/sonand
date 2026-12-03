import { useState, type FormEvent } from 'react'
import { Loader2, Lock, Send } from 'lucide-react'
import { toast } from 'sonner'
import { Button } from '@/components/ui/button'
import { Label } from '@/components/ui/label'
import { Switch } from '@/components/ui/switch'
import { Textarea } from '@/components/ui/textarea'
import { cn } from '@/lib/utils'
import { useAddMessage } from '../api'
import { FilePicker } from './attachments'

export function ReplyBox({ ticketId, canInternal, hint }: { ticketId: number; canInternal: boolean; hint?: string }) {
  const add = useAddMessage(ticketId)
  const [body, setBody] = useState('')
  const [internal, setInternal] = useState(false)
  const [files, setFiles] = useState<File[]>([])

  const submit = (e: FormEvent) => {
    e.preventDefault()
    if (!body.trim() && !files.length) return
    const sent = { body: body.trim(), internal, files }
    // limpa já no envio (permite continuar digitando); restaura se falhar
    setBody('')
    setFiles([])
    add.mutate(sent, {
      onSuccess: () => toast.success(sent.internal ? 'Nota interna adicionada' : 'Resposta enviada'),
      onError: (err) => {
        setBody((current) => current || sent.body)
        setFiles((current) => (current.length ? current : sent.files))
        toast.error(err.message)
      },
    })
  }

  return (
    <form
      onSubmit={submit}
      className={cn('space-y-3 rounded-lg border bg-card p-3 shadow-xs', internal && 'border-amber-300 bg-amber-50/60')}
    >
      <Textarea
        value={body}
        onChange={(e) => setBody(e.target.value)}
        rows={3}
        placeholder={internal ? 'Nota visível apenas para a TI…' : 'Escreva uma resposta…'}
        aria-label="Mensagem"
        className="border-0 bg-transparent shadow-none focus-visible:ring-0"
        onKeyDown={(e) => {
          if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) submit(e)
        }}
      />
      <FilePicker files={files} onChange={setFiles} compact />
      <div className="flex flex-wrap items-center justify-between gap-2 border-t pt-3">
        {canInternal ? (
          <div className="flex items-center gap-2">
            <Switch id="internal" checked={internal} onCheckedChange={setInternal} />
            <Label htmlFor="internal" className="font-normal text-muted-foreground">
              <Lock className="size-3.5" /> Nota interna
            </Label>
          </div>
        ) : (
          <span className="text-xs text-muted-foreground">{hint}</span>
        )}
        <Button type="submit" size="sm" disabled={add.isPending || (!body.trim() && !files.length)}>
          {add.isPending ? <Loader2 className="animate-spin" /> : <Send />}
          {internal ? 'Adicionar nota' : 'Enviar'}
        </Button>
      </div>
    </form>
  )
}
