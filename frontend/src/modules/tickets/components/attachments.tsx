import { useRef, useState } from 'react'
import { FileText, ImageIcon, Loader2, Paperclip, X } from 'lucide-react'
import { toast } from 'sonner'
import { Button } from '@/components/ui/button'
import { apiBlob } from '@/lib/api'
import { formatBytes } from '@/lib/format'
import { cn } from '@/lib/utils'
import { ACCEPTED_FILES } from '../labels'
import { validateFiles } from '../fileValidation'
import type { Attachment } from '../types'

export function AttachmentLink({ ticketId, attachment }: { ticketId: number; attachment: Attachment }) {
  const [loading, setLoading] = useState(false)
  const Icon = attachment.content_type.startsWith('image/') ? ImageIcon : FileText

  const open = async () => {
    // abre a aba já no clique (evita bloqueio de pop-up) e preenche após o download autenticado
    const win = window.open('', '_blank')
    setLoading(true)
    try {
      const blob = await apiBlob(`/tickets/${ticketId}/attachments/${attachment.id}`)
      const url = URL.createObjectURL(blob)
      if (win) win.location.href = url
      else window.location.href = url
      setTimeout(() => URL.revokeObjectURL(url), 60_000)
    } catch (e) {
      win?.close()
      toast.error((e as Error).message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <button
      type="button"
      onClick={open}
      className="group inline-flex max-w-full items-center gap-2 rounded-md border bg-card px-2.5 py-1.5 text-left text-sm hover:border-primary/40 hover:bg-accent"
    >
      {loading ? <Loader2 className="size-4 animate-spin text-muted-foreground" /> : <Icon className="size-4 text-primary" />}
      <span className="truncate group-hover:underline">{attachment.filename}</span>
      <span className="shrink-0 text-xs text-muted-foreground">{formatBytes(attachment.size)}</span>
    </button>
  )
}

export function AttachmentList({ ticketId, attachments }: { ticketId: number; attachments: Attachment[] }) {
  if (!attachments.length) return null
  return (
    <div className="flex flex-wrap gap-2">
      {attachments.map((a) => (
        <AttachmentLink key={a.id} ticketId={ticketId} attachment={a} />
      ))}
    </div>
  )
}

export function FilePicker({
  files,
  onChange,
  compact = false,
}: {
  files: File[]
  onChange: (files: File[]) => void
  compact?: boolean
}) {
  const input = useRef<HTMLInputElement>(null)
  const [dragging, setDragging] = useState(false)

  const add = (list: FileList | null) => {
    if (!list) return
    const { ok, errors } = validateFiles(Array.from(list))
    errors.forEach((e) => toast.error(e))
    onChange([...files, ...ok])
    if (input.current) input.current.value = ''
  }

  return (
    <div className="space-y-2">
      <input
        ref={input}
        type="file"
        multiple
        accept={ACCEPTED_FILES}
        className="hidden"
        onChange={(e) => add(e.target.files)}
        data-testid="file-input"
      />
      {compact ? (
        <Button type="button" variant="ghost" size="sm" onClick={() => input.current?.click()}>
          <Paperclip /> Anexar
        </Button>
      ) : (
        <button
          type="button"
          onClick={() => input.current?.click()}
          onDragOver={(e) => {
            e.preventDefault()
            setDragging(true)
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={(e) => {
            e.preventDefault()
            setDragging(false)
            add(e.dataTransfer.files)
          }}
          className={cn(
            'flex w-full flex-col items-center gap-1 rounded-lg border border-dashed px-4 py-5 text-sm text-muted-foreground transition-colors hover:border-primary/50 hover:bg-accent/40',
            dragging && 'border-primary bg-accent/60',
          )}
        >
          <Paperclip className="size-5 text-primary" />
          <span>
            <span className="font-medium text-primary">Clique para anexar</span> ou arraste arquivos aqui
          </span>
          <span className="text-xs">Imagens ou PDF, até 10 MB cada</span>
        </button>
      )}
      {files.length > 0 && (
        <ul className="flex flex-wrap gap-2">
          {files.map((f, i) => (
            <li key={`${f.name}-${i}`} className="inline-flex items-center gap-2 rounded-md border bg-muted/50 py-1 pr-1 pl-2.5 text-sm">
              <span className="max-w-48 truncate">{f.name}</span>
              <span className="text-xs text-muted-foreground">{formatBytes(f.size)}</span>
              <button
                type="button"
                aria-label={`Remover ${f.name}`}
                onClick={() => onChange(files.filter((_, j) => j !== i))}
                className="rounded p-0.5 text-muted-foreground hover:bg-background hover:text-foreground"
              >
                <X className="size-3.5" />
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
