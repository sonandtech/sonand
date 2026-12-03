import { useEffect, useMemo, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { AlertTriangle, ArrowUpFromLine, Boxes, Package, PackageOpen, Plus, Search, X } from 'lucide-react'
import { StatCard } from '@/components/StatCard'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Select, SelectContent, SelectItem, SelectSeparator, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Skeleton } from '@/components/ui/skeleton'
import { Switch } from '@/components/ui/switch'
import { Label } from '@/components/ui/label'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { cn } from '@/lib/utils'
import { useInventorySummary, useItems, type ItemFilters } from './api'
import { ItemForm } from './ItemForm'
import { CATEGORIES, CATEGORY_LABEL } from './labels'
import type { ItemCategory } from './types'

const ALL = '__all__'

export function InventoryListPage() {
  const navigate = useNavigate()
  const [params, setParams] = useSearchParams()
  const [search, setSearch] = useState(params.get('q') ?? '')
  const [creating, setCreating] = useState(false)
  const { data: summary } = useInventorySummary()

  const filters: ItemFilters = useMemo(
    () => ({
      q: params.get('q') ?? undefined,
      category: (params.get('category') as ItemCategory) ?? undefined,
      low_stock: params.get('low') === '1' || undefined,
      include_inactive: params.get('inactive') === '1' || undefined,
    }),
    [params],
  )
  const { data: items, isLoading } = useItems(filters)

  const set = (key: string, value: string | undefined) => {
    const next = new URLSearchParams(params)
    if (value) next.set(key, value)
    else next.delete(key)
    setParams(next, { replace: true })
  }

  useEffect(() => {
    const id = setTimeout(() => {
      if ((params.get('q') ?? '') !== search.trim()) set('q', search.trim() || undefined)
    }, 300)
    return () => clearTimeout(id)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [search])

  const filtered = !!(filters.q || filters.category || filters.low_stock || filters.include_inactive)

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Estoque</h1>
          <p className="text-sm text-muted-foreground">Itens de TI, saldos e movimentações.</p>
        </div>
        <Button onClick={() => setCreating((v) => !v)} variant={creating ? 'outline' : 'default'}>
          {creating ? <X /> : <Plus />} {creating ? 'Cancelar' : 'Novo item'}
        </Button>
      </div>

      <div className="grid grid-cols-2 gap-3 xl:grid-cols-4">
        <StatCard label="Itens cadastrados" value={summary?.items} icon={Boxes} />
        <StatCard label="Unidades em estoque" value={summary?.units} icon={Package} tone="text-sky-700 bg-sky-50" />
        <StatCard
          label="Abaixo do mínimo"
          value={summary?.low_stock}
          icon={AlertTriangle}
          tone="text-red-700 bg-red-50"
          alert={(summary?.low_stock ?? 0) > 0}
          active={!!filters.low_stock}
          onClick={() => set('low', filters.low_stock ? undefined : '1')}
        />
        <StatCard label="Saídas em 30 dias" value={summary?.exits_30d} icon={ArrowUpFromLine} tone="text-amber-700 bg-amber-50" />
      </div>

      {creating && (
        <Card>
          <CardHeader>
            <CardTitle>Novo item</CardTitle>
          </CardHeader>
          <CardContent>
            <ItemForm onDone={(item) => navigate(`/estoque/${item.id}`)} />
          </CardContent>
        </Card>
      )}

      <div className="flex flex-wrap items-center gap-3">
        <div className="relative min-w-56 flex-1">
          <Search className="absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            className="pl-9"
            placeholder="Buscar por nome, código ou local"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            aria-label="Buscar itens"
          />
        </div>
        <Select value={filters.category ?? ALL} onValueChange={(v) => set('category', v === ALL ? undefined : v)}>
          <SelectTrigger aria-label="Categoria" className="w-52">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value={ALL}>Todas as categorias</SelectItem>
            <SelectSeparator />
            {CATEGORIES.map((c) => (
              <SelectItem key={c} value={c}>
                {CATEGORY_LABEL[c]}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
        <div className="flex items-center gap-2">
          <Switch id="inactive" checked={!!filters.include_inactive} onCheckedChange={(on) => set('inactive', on ? '1' : undefined)} />
          <Label htmlFor="inactive" className="text-sm font-normal">
            Mostrar inativos
          </Label>
        </div>
        {filtered && (
          <Button
            variant="ghost"
            size="sm"
            onClick={() => {
              setSearch('')
              setParams(new URLSearchParams(), { replace: true })
            }}
          >
            <X /> Limpar
          </Button>
        )}
      </div>

      <div className="overflow-hidden rounded-xl border bg-card">
        {isLoading ? (
          <div className="space-y-2 p-4">
            {Array.from({ length: 5 }, (_, i) => (
              <Skeleton key={i} className="h-10" />
            ))}
          </div>
        ) : !items?.length ? (
          <div className="flex flex-col items-center gap-2 py-16 text-center">
            <PackageOpen className="size-8 text-muted-foreground" />
            <p className="font-medium">{filtered ? 'Nenhum item encontrado' : 'Nenhum item cadastrado'}</p>
            <p className="text-sm text-muted-foreground">
              {filtered ? 'Ajuste os filtros da busca.' : 'Cadastre o primeiro item em “Novo item”.'}
            </p>
          </div>
        ) : (
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Código</TableHead>
                <TableHead>Item</TableHead>
                <TableHead>Categoria</TableHead>
                <TableHead>Local</TableHead>
                <TableHead className="text-right">Saldo</TableHead>
                <TableHead className="text-right">Mínimo</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {items.map((i) => (
                <TableRow key={i.id} className={cn('cursor-pointer', !i.is_active && 'opacity-60')} onClick={() => navigate(`/estoque/${i.id}`)}>
                  <TableCell className="font-mono text-xs">{i.sku}</TableCell>
                  <TableCell>
                    <Link to={`/estoque/${i.id}`} className="font-medium hover:underline" onClick={(e) => e.stopPropagation()}>
                      {i.name}
                    </Link>
                    {!i.is_active && <Badge variant="outline" className="ml-2">Inativo</Badge>}
                  </TableCell>
                  <TableCell className="text-muted-foreground">{CATEGORY_LABEL[i.category]}</TableCell>
                  <TableCell className="text-muted-foreground">{i.location ?? '—'}</TableCell>
                  <TableCell className="text-right">
                    <span className={cn('font-semibold tabular-nums', i.low_stock && 'text-red-700')}>
                      {i.quantity} <span className="text-xs font-normal text-muted-foreground">{i.unit}</span>
                    </span>
                    {i.low_stock && <AlertTriangle className="ml-1 inline size-3.5 text-red-600" aria-label="Abaixo do mínimo" />}
                  </TableCell>
                  <TableCell className="text-right text-muted-foreground tabular-nums">{i.min_quantity}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        )}
      </div>
    </div>
  )
}
