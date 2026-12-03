import { useState, type FormEvent } from 'react'
import { Loader2 } from 'lucide-react'
import { toast } from 'sonner'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Textarea } from '@/components/ui/textarea'
import { useSaveItem } from './api'
import { CATEGORIES, CATEGORY_LABEL } from './labels'
import type { Item, ItemCategory } from './types'

/** Cadastro (sem `item`) ou edição de um item do estoque. */
export function ItemForm({ item, onDone }: { item?: Item; onDone: (saved: Item) => void }) {
  const save = useSaveItem(item?.id)
  const [sku, setSku] = useState(item?.sku ?? '')
  const [name, setName] = useState(item?.name ?? '')
  const [category, setCategory] = useState<ItemCategory>(item?.category ?? 'peripheral')
  const [unit, setUnit] = useState(item?.unit ?? 'un')
  const [minQty, setMinQty] = useState(String(item?.min_quantity ?? 0))
  const [initial, setInitial] = useState('0')
  const [location, setLocation] = useState(item?.location ?? '')
  const [notes, setNotes] = useState(item?.notes ?? '')

  const submit = (e: FormEvent) => {
    e.preventDefault()
    const data = {
      sku: sku.trim(),
      name: name.trim(),
      category,
      unit: unit.trim() || 'un',
      min_quantity: Number(minQty) || 0,
      location: location.trim() || null,
      notes: notes.trim() || null,
      ...(item ? {} : { initial_quantity: Number(initial) || 0 }),
    }
    save.mutate(data, {
      onSuccess: (saved) => {
        toast.success(item ? 'Item atualizado' : 'Item cadastrado')
        onDone(saved)
      },
      onError: (err) => toast.error(err.message),
    })
  }

  return (
    <form onSubmit={submit} className="grid gap-4 sm:grid-cols-2">
      <div className="space-y-1.5">
        <Label htmlFor="sku">Código (SKU)</Label>
        <Input id="sku" value={sku} onChange={(e) => setSku(e.target.value)} required maxLength={40} placeholder="NB-DELL-5440" />
      </div>
      <div className="space-y-1.5">
        <Label htmlFor="item-name">Nome</Label>
        <Input id="item-name" value={name} onChange={(e) => setName(e.target.value)} required maxLength={200} />
      </div>
      <div className="space-y-1.5">
        <Label>Categoria</Label>
        <Select value={category} onValueChange={(v) => setCategory(v as ItemCategory)}>
          <SelectTrigger aria-label="Categoria" className="w-full">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            {CATEGORIES.map((c) => (
              <SelectItem key={c} value={c}>
                {CATEGORY_LABEL[c]}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>
      <div className="grid grid-cols-2 gap-3">
        <div className="space-y-1.5">
          <Label htmlFor="unit">Unidade</Label>
          <Input id="unit" value={unit} onChange={(e) => setUnit(e.target.value)} maxLength={20} />
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="min">Estoque mínimo</Label>
          <Input id="min" type="number" min={0} value={minQty} onChange={(e) => setMinQty(e.target.value)} />
        </div>
      </div>
      {!item && (
        <div className="space-y-1.5">
          <Label htmlFor="initial">Quantidade inicial</Label>
          <Input id="initial" type="number" min={0} value={initial} onChange={(e) => setInitial(e.target.value)} />
        </div>
      )}
      <div className="space-y-1.5">
        <Label htmlFor="location">Local</Label>
        <Input id="location" value={location} onChange={(e) => setLocation(e.target.value)} maxLength={120} placeholder="Sala de TI, armário 2" />
      </div>
      <div className="space-y-1.5 sm:col-span-2">
        <Label htmlFor="notes">Observações</Label>
        <Textarea id="notes" value={notes} onChange={(e) => setNotes(e.target.value)} rows={2} />
      </div>
      <div className="sm:col-span-2">
        <Button type="submit" disabled={save.isPending}>
          {save.isPending && <Loader2 className="animate-spin" />}
          {item ? 'Salvar alterações' : 'Cadastrar item'}
        </Button>
      </div>
    </form>
  )
}
