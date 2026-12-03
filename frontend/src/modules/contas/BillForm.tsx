import { useState, type FormEvent, type ReactNode } from 'react'
import { Loader2 } from 'lucide-react'
import { toast } from 'sonner'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Textarea } from '@/components/ui/textarea'
import { useSaveBill } from './api'
import { formatCNPJ, parseBRL, toInputBRL } from './format'
import type { Bill, BillInput } from './types'

/** Nova conta (sem `bill`) ou edição dos dados extraídos. */
export function BillForm({
  bill,
  onDone,
  extraActions,
}: {
  bill?: Bill
  onDone?: (b: Bill) => void
  extraActions?: ReactNode
}) {
  const save = useSaveBill(bill?.id)
  const [supplier, setSupplier] = useState(bill?.supplier_name ?? '')
  const [doc, setDoc] = useState(bill?.supplier_document ? formatCNPJ(bill.supplier_document) : '')
  const [description, setDescription] = useState(bill?.description ?? '')
  const [amount, setAmount] = useState(toInputBRL(bill?.amount ?? null))
  const [due, setDue] = useState(bill?.due_date ?? '')
  const [barcode, setBarcode] = useState(bill?.barcode_formatted ?? '')
  const [notes, setNotes] = useState(bill?.notes ?? '')

  const submit = (e: FormEvent) => {
    e.preventDefault()
    const parsed = amount.trim() ? parseBRL(amount) : null
    if (amount.trim() && !parsed) return toast.error('Valor inválido')
    const data: BillInput = {
      supplier_name: supplier.trim() || null,
      supplier_document: doc.trim() || null,
      description: description.trim() || null,
      amount: parsed,
      due_date: due || null,
      barcode: barcode.trim() || null,
      notes: notes.trim() || null,
    }
    save.mutate(data, {
      onSuccess: (b) => {
        toast.success(bill ? 'Conta atualizada' : 'Conta cadastrada')
        onDone?.(b)
      },
      onError: (err) => toast.error(err.message),
    })
  }

  return (
    <form onSubmit={submit} className="grid gap-4 sm:grid-cols-2">
      <div className="space-y-1.5">
        <Label htmlFor="b-supplier">Fornecedor</Label>
        <Input id="b-supplier" value={supplier} onChange={(e) => setSupplier(e.target.value)} maxLength={200} required={!bill} />
      </div>
      <div className="space-y-1.5">
        <Label htmlFor="b-doc">CNPJ/CPF</Label>
        <Input id="b-doc" value={doc} onChange={(e) => setDoc(e.target.value)} maxLength={20} inputMode="numeric" />
      </div>
      <div className="space-y-1.5 sm:col-span-2">
        <Label htmlFor="b-desc">Descrição</Label>
        <Input id="b-desc" value={description} onChange={(e) => setDescription(e.target.value)} maxLength={300} placeholder="Link de internet, licenças…" />
      </div>
      <div className="space-y-1.5">
        <Label htmlFor="b-amount">Valor (R$)</Label>
        <Input id="b-amount" value={amount} onChange={(e) => setAmount(e.target.value)} inputMode="decimal" placeholder="0,00" />
      </div>
      <div className="space-y-1.5">
        <Label htmlFor="b-due">Vencimento</Label>
        <Input id="b-due" type="date" value={due} onChange={(e) => setDue(e.target.value)} />
      </div>
      <div className="space-y-1.5 sm:col-span-2">
        <Label htmlFor="b-barcode">Linha digitável</Label>
        <Input
          id="b-barcode"
          value={barcode}
          onChange={(e) => setBarcode(e.target.value)}
          className="font-mono text-xs"
          placeholder="Cole aqui: valor e vencimento são preenchidos a partir dela"
        />
      </div>
      <div className="space-y-1.5 sm:col-span-2">
        <Label htmlFor="b-notes">Observações</Label>
        <Textarea id="b-notes" value={notes} onChange={(e) => setNotes(e.target.value)} rows={2} />
      </div>
      <div className="flex flex-wrap gap-2 sm:col-span-2">
        <Button type="submit" disabled={save.isPending} variant={bill ? 'outline' : 'default'}>
          {save.isPending && <Loader2 className="animate-spin" />}
          {bill ? 'Salvar dados' : 'Cadastrar conta'}
        </Button>
        {extraActions}
      </div>
    </form>
  )
}
