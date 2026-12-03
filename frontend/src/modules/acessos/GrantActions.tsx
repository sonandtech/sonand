import { useState } from 'react'
import { Loader2, RotateCw } from 'lucide-react'
import { toast } from 'sonner'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { useGrantAction } from './api'
import type { Grant } from './types'

/** Revogar (com motivo) e tentar de novo quando a integração falhou. */
export function GrantActions({ grant, compact }: { grant: Grant; compact?: boolean }) {
  const action = useGrantAction()
  const [confirming, setConfirming] = useState(false)
  const [reason, setReason] = useState('')
  const busy = action.isPending

  const run = (kind: 'revoke' | 'retry') =>
    action.mutate(
      { id: grant.id, action: kind, reason: reason.trim() || undefined },
      {
        onSuccess: (g) => {
          setConfirming(false)
          if (g.status === 'failed' || g.last_error) toast.error(g.last_error ?? 'Falhou de novo')
          else toast.success(kind === 'revoke' || g.status === 'revoked' ? 'Acesso revogado' : 'Acesso concedido')
        },
        onError: (e) => toast.error(e.message),
      },
    )

  if (grant.status === 'revoked') return null
  if (confirming)
    return (
      <div className={compact ? 'space-y-2' : 'flex items-center justify-end gap-2'}>
        <Input
          autoFocus
          placeholder="Motivo (opcional)"
          value={reason}
          onChange={(e) => setReason(e.target.value)}
          className={compact ? '' : 'h-8 w-44'}
          aria-label="Motivo da revogação"
        />
        <div className="flex justify-end gap-2">
          <Button size="sm" variant="ghost" onClick={() => setConfirming(false)} disabled={busy}>
            Cancelar
          </Button>
          <Button size="sm" variant="destructive" onClick={() => run('revoke')} disabled={busy}>
            {busy && <Loader2 className="animate-spin" />} Confirmar
          </Button>
        </div>
      </div>
    )
  return (
    <div className="flex justify-end gap-1">
      {(grant.status === 'failed' || grant.last_error) && (
        <Button size="sm" variant="outline" onClick={() => run('retry')} disabled={busy}>
          {busy ? <Loader2 className="animate-spin" /> : <RotateCw />} Tentar de novo
        </Button>
      )}
      <Button size="sm" variant="ghost" className="text-destructive" onClick={() => setConfirming(true)} disabled={busy}>
        {grant.status === 'failed' ? 'Descartar' : 'Revogar'}
      </Button>
    </div>
  )
}
