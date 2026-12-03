import { History, Lock } from 'lucide-react'
import { formatDateTime, formatRelative, initials } from '@/lib/format'
import { cn } from '@/lib/utils'
import { describeEvent } from '../labels'
import type { Message, TicketDetail, TicketEvent } from '../types'
import { AttachmentList } from './attachments'

type Item = { kind: 'message'; at: string; message: Message } | { kind: 'event'; at: string; event: TicketEvent }

export function Conversation({ ticket, currentUserId }: { ticket: TicketDetail; currentUserId: number }) {
  const items: Item[] = [
    ...ticket.messages.map((m) => ({ kind: 'message' as const, at: m.created_at, message: m })),
    ...ticket.events
      .filter((e) => e.type !== 'created')
      .map((e) => ({ kind: 'event' as const, at: e.created_at, event: e })),
  ].sort((a, b) => a.at.localeCompare(b.at))

  if (!items.length) {
    return <p className="py-6 text-center text-sm text-muted-foreground">Nenhuma resposta ainda.</p>
  }

  return (
    <ol className="space-y-4">
      {items.map((item) =>
        item.kind === 'event' ? (
          <li key={`e${item.event.id}`} className="flex items-center gap-2 pl-1 text-xs text-muted-foreground">
            <History className="size-3.5 shrink-0" />
            <span>
              <span className="font-medium text-foreground/80">{item.event.actor.name}</span>{' '}
              {describeEvent(item.event.type, item.event.from_value, item.event.to_value, item.event.actor.name)}
            </span>
            <span title={formatDateTime(item.at)}>· {formatRelative(item.at)}</span>
          </li>
        ) : (
          <li key={`m${item.message.id}`} className="flex gap-3">
            <Avatar name={item.message.author.name} highlight={item.message.author.id === currentUserId} />
            <div
              className={cn(
                'min-w-0 flex-1 rounded-lg border bg-card px-4 py-3 shadow-xs',
                item.message.internal && 'border-amber-200 bg-amber-50/70',
              )}
            >
              <div className="mb-1 flex flex-wrap items-center gap-x-2 text-sm">
                <span className="font-medium">{item.message.author.name}</span>
                {item.message.internal && (
                  <span className="inline-flex items-center gap-1 rounded bg-amber-100 px-1.5 py-0.5 text-xs font-medium text-amber-800">
                    <Lock className="size-3" /> Nota interna
                  </span>
                )}
                <span className="text-xs text-muted-foreground" title={formatDateTime(item.at)}>
                  {formatRelative(item.at)}
                </span>
              </div>
              {item.message.body && <p className="text-sm whitespace-pre-wrap break-words">{item.message.body}</p>}
              {item.message.attachments.length > 0 && (
                <div className="mt-2">
                  <AttachmentList ticketId={ticket.id} attachments={item.message.attachments} />
                </div>
              )}
            </div>
          </li>
        ),
      )}
    </ol>
  )
}

export function Avatar({ name, highlight = false }: { name: string; highlight?: boolean }) {
  return (
    <span
      aria-hidden
      className={cn(
        'flex size-8 shrink-0 items-center justify-center rounded-full text-xs font-semibold',
        highlight ? 'bg-primary text-primary-foreground' : 'bg-secondary text-secondary-foreground',
      )}
    >
      {initials(name)}
    </span>
  )
}
