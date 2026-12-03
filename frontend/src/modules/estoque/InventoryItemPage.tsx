import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { AlertTriangle, ArrowLeft, Loader2, Pencil, X } from 'lucide-react'
import { toast } from 'sonner'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Skeleton } from '@/components/ui/skeleton'
import { useItem, useSaveItem } from './api'
import { ItemForm } from './ItemForm'
import { CATEGORY_LABEL } from './labels'
import { MovementForm } from './MovementForm'
import { MovementsTable } from './MovementsTable'

export function InventoryItemPage() {
  const id = Number(useParams().id)
  const { data: item, isLoading, error } = useItem(id)
  const [editing, setEditing] = useState(false)
  const toggle = useSaveItem(id)

  if (isLoading) return <Skeleton className="h-64" />
  if (error || !item)
    return (
      <div className="py-16 text-center text-sm text-muted-foreground">
        {error?.message ?? 'Item não encontrado.'}{' '}
        <Link to="/estoque" className="text-primary hover:underline">
          Voltar ao estoque
        </Link>
      </div>
    )

  return (
    <div className="space-y-6">
      <Link to="/estoque" className="inline-flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground">
        <ArrowLeft className="size-4" /> Estoque
      </Link>

      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="font-mono text-xs text-muted-foreground">{item.sku}</p>
          <h1 className="text-2xl font-semibold tracking-tight">
            {item.name} {!item.is_active && <Badge variant="outline">Inativo</Badge>}
          </h1>
          <p className="text-sm text-muted-foreground">
            {CATEGORY_LABEL[item.category]}
            {item.location && ` · ${item.location}`}
          </p>
        </div>
        <div className="flex gap-2">
          <Button variant="outline" onClick={() => setEditing((v) => !v)}>
            {editing ? <X /> : <Pencil />} {editing ? 'Cancelar' : 'Editar'}
          </Button>
          <Button
            variant="ghost"
            disabled={toggle.isPending}
            onClick={() =>
              toggle.mutate(
                { is_active: !item.is_active },
                {
                  onSuccess: () => toast.success(item.is_active ? 'Item inativado' : 'Item reativado'),
                  onError: (e) => toast.error(e.message),
                },
              )
            }
          >
            {toggle.isPending && <Loader2 className="animate-spin" />}
            {item.is_active ? 'Inativar' : 'Reativar'}
          </Button>
        </div>
      </div>

      {editing && (
        <Card>
          <CardHeader>
            <CardTitle>Editar item</CardTitle>
          </CardHeader>
          <CardContent>
            <ItemForm item={item} onDone={() => setEditing(false)} />
          </CardContent>
        </Card>
      )}

      <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_20rem]">
        <div className="space-y-6">
          <div className="grid grid-cols-2 gap-3">
            <Card className={item.low_stock ? 'border-red-200 bg-red-50/40' : ''}>
              <CardContent>
                <p className="text-sm text-muted-foreground">Saldo</p>
                <p className={`text-3xl font-semibold tabular-nums ${item.low_stock ? 'text-red-700' : ''}`}>
                  {item.quantity} <span className="text-base font-normal text-muted-foreground">{item.unit}</span>
                </p>
                {item.low_stock && (
                  <p className="mt-1 flex items-center gap-1 text-xs text-red-700">
                    <AlertTriangle className="size-3.5" /> Abaixo do mínimo — providencie reposição
                  </p>
                )}
              </CardContent>
            </Card>
            <Card>
              <CardContent>
                <p className="text-sm text-muted-foreground">Estoque mínimo</p>
                <p className="text-3xl font-semibold tabular-nums">{item.min_quantity}</p>
              </CardContent>
            </Card>
          </div>
          {item.notes && <p className="rounded-lg border bg-card p-3 text-sm whitespace-pre-line">{item.notes}</p>}
          <Card className="gap-2">
            <CardHeader>
              <CardTitle>Movimentações</CardTitle>
            </CardHeader>
            <CardContent className="px-0">
              <MovementsTable movements={item.movements} />
            </CardContent>
          </Card>
        </div>
        {item.is_active && (
          <Card className="h-fit gap-3">
            <CardHeader>
              <CardTitle className="text-sm">Registrar movimentação</CardTitle>
            </CardHeader>
            <CardContent>
              <MovementForm item={item} />
            </CardContent>
          </Card>
        )}
      </div>
    </div>
  )
}
