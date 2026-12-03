import { Link, useParams } from 'react-router-dom'
import { ArrowLeft, Building2, Mail, Plug } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'
import { Skeleton } from '@/components/ui/skeleton'
import { useCurrentUser } from '@/lib/auth'
import { formatDateTime } from '@/lib/format'
import { useTicket } from '../api'
import { AttachmentList } from '../components/attachments'
import { StatusBadge } from '../components/badges'
import { Avatar, Conversation } from '../components/Conversation'
import { ReplyBox } from '../components/ReplyBox'
import { TicketSidebar } from '../components/TicketSidebar'
import { CATEGORY_LABEL } from '../labels'

export function TicketDetailPage() {
  const { id } = useParams()
  const user = useCurrentUser()
  const { data: ticket, isLoading, isError, error } = useTicket(Number(id))

  if (isLoading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-8 w-1/2" />
        <Skeleton className="h-40 w-full" />
      </div>
    )
  }
  if (isError || !ticket) {
    return (
      <div className="py-16 text-center">
        <p className="font-medium">{(error as Error | null)?.message ?? 'Chamado não encontrado.'}</p>
        <Button variant="link" asChild>
          <Link to="/tickets">Voltar para chamados</Link>
        </Button>
      </div>
    )
  }

  return (
    <div className="space-y-5">
      <div>
        <Button variant="link" asChild className="h-auto px-0 text-muted-foreground">
          <Link to="/tickets">
            <ArrowLeft /> Chamados
          </Link>
        </Button>
        <div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1">
          <span className="font-mono text-sm text-muted-foreground">{ticket.code}</span>
          <StatusBadge status={ticket.status} />
          <span className="inline-flex items-center gap-1 text-sm text-muted-foreground">
            <Building2 className="size-3.5" aria-hidden /> {ticket.department.name}
          </span>
          {ticket.source !== 'web' && (
            <span className="inline-flex items-center gap-1 text-sm text-muted-foreground">
              {ticket.source === 'email' ? <Mail className="size-3.5" aria-hidden /> : <Plug className="size-3.5" aria-hidden />}
              {ticket.source === 'email' ? 'aberto por e-mail' : 'aberto por integração'}
            </span>
          )}
        </div>
        <h1 className="mt-1 text-3xl font-semibold">{ticket.title}</h1>
      </div>

      <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_18rem]">
        <div className="space-y-6">
          <Card className="gap-3">
            <CardContent className="space-y-3">
              <div className="flex items-center gap-3">
                <Avatar name={ticket.requester.name} highlight={ticket.requester.id === user.id} />
                <div className="text-sm">
                  <span className="font-medium">{ticket.requester.name}</span>{' '}
                  <span className="text-muted-foreground">
                    abriu em {formatDateTime(ticket.created_at)} · {CATEGORY_LABEL[ticket.category]}
                  </span>
                </div>
              </div>
              <p className="text-sm whitespace-pre-wrap break-words">{ticket.description}</p>
              <AttachmentList ticketId={ticket.id} attachments={ticket.attachments} />
            </CardContent>
          </Card>

          <section className="space-y-4">
            <h2 className="text-sm font-semibold text-muted-foreground">Atividade</h2>
            <Conversation ticket={ticket} currentUserId={user.id} />
            {ticket.status === 'closed' ? (
              <p className="rounded-lg border border-dashed p-4 text-center text-sm text-muted-foreground">
                Este chamado está fechado.{' '}
                {!ticket.can_manage && (
                  <>
                    Precisa de algo mais?{' '}
                    <Link to="/tickets/novo" className="text-primary underline-offset-4 hover:underline">
                      Abra um novo chamado
                    </Link>
                    .
                  </>
                )}
              </p>
            ) : (
              <ReplyBox
                ticketId={ticket.id}
                canInternal={ticket.can_manage}
                hint={ticket.status === 'waiting_user' ? 'A TI está aguardando sua resposta.' : undefined}
              />
            )}
          </section>
        </div>

        <aside>
          <TicketSidebar ticket={ticket} user={user} />
        </aside>
      </div>
    </div>
  )
}
