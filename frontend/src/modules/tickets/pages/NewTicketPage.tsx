import { useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { ArrowLeft, Loader2 } from 'lucide-react'
import { toast } from 'sonner'
import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Textarea } from '@/components/ui/textarea'
import { useDepartments } from '@/modules/setores/api'
import { useCreateTicket } from '../api'
import { FilePicker } from '../components/attachments'
import { CATEGORIES, CATEGORY_LABEL, PRIORITIES, PRIORITY_LABEL } from '../labels'
import type { Category, Priority } from '../types'

const HINTS: Record<Category, string> = {
  equipment_request: 'Qual equipamento, para quem e até quando precisa.',
  technical_issue: 'O que aconteceu, desde quando, e a mensagem de erro (um print ajuda muito).',
  system_access: 'Qual sistema, que tipo de acesso e para quem.',
  physical_access: 'Qual local/porta, para quem e em quais horários.',
  other: 'Descreva o que você precisa.',
}

export function NewTicketPage() {
  const navigate = useNavigate()
  const create = useCreateTicket()
  const [title, setTitle] = useState('')
  const [description, setDescription] = useState('')
  const [category, setCategory] = useState<Category | ''>('')
  const [priority, setPriority] = useState<Priority>('medium')
  const [files, setFiles] = useState<File[]>([])
  const [submitted, setSubmitted] = useState(false)
  const { data: departments } = useDepartments()
  const [departmentId, setDepartmentId] = useState('')
  // com um setor só, ele é o destino automático (o backend escolhe)
  const chooseDepartment = (departments?.length ?? 0) > 1
  const missingDepartment = chooseDepartment && !departmentId
  const department = departments?.find((d) => String(d.id) === departmentId)

  const submit = (e: FormEvent) => {
    e.preventDefault()
    setSubmitted(true)
    if (!title.trim() || !description.trim() || !category || missingDepartment) return
    create.mutate(
      {
        title: title.trim(),
        description: description.trim(),
        category,
        priority,
        files,
        department_id: chooseDepartment ? Number(departmentId) : undefined,
      },
      {
        onSuccess: (t) => {
          toast.success(`Chamado ${t.code} aberto`)
          navigate(`/tickets/${t.id}`)
        },
        onError: (err) => toast.error(err.message),
      },
    )
  }

  const invalid = (v: string) => submitted && !v.trim()

  return (
    <div className="mx-auto max-w-2xl space-y-5">
      <div>
        <Button variant="link" asChild className="h-auto px-0 text-muted-foreground">
          <Link to="/tickets">
            <ArrowLeft /> Voltar para chamados
          </Link>
        </Button>
        <h1 className="mt-1 text-3xl font-semibold">Novo chamado</h1>
        <p className="text-sm text-muted-foreground">
          {chooseDepartment
            ? 'Escolha o setor e conte o que você precisa. Você acompanha tudo por aqui.'
            : 'Conte para a TI o que você precisa. Você acompanha tudo por aqui.'}
        </p>
      </div>

      <Card>
        <CardContent>
          <form onSubmit={submit} className="space-y-5" noValidate>
            {chooseDepartment && (
              <div className="space-y-2">
                <Label htmlFor="department">Setor</Label>
                <Select value={departmentId} onValueChange={setDepartmentId}>
                  <SelectTrigger id="department" aria-invalid={submitted && missingDepartment}>
                    <SelectValue placeholder="Para qual setor é o chamado?" />
                  </SelectTrigger>
                  <SelectContent>
                    {departments!.map((d) => (
                      <SelectItem key={d.id} value={String(d.id)}>
                        {d.name}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
                {department?.description && <p className="text-xs text-muted-foreground">{department.description}</p>}
              </div>
            )}
            <div className="grid gap-4 sm:grid-cols-2">
              <div className="space-y-2">
                <Label htmlFor="category">Categoria</Label>
                <Select value={category} onValueChange={(v) => setCategory(v as Category)}>
                  <SelectTrigger id="category" aria-invalid={submitted && !category}>
                    <SelectValue placeholder="Selecione" />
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
              <div className="space-y-2">
                <Label htmlFor="priority">Prioridade</Label>
                <Select value={priority} onValueChange={(v) => setPriority(v as Priority)}>
                  <SelectTrigger id="priority">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    {PRIORITIES.map((p) => (
                      <SelectItem key={p} value={p}>
                        {PRIORITY_LABEL[p]}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
            </div>

            <div className="space-y-2">
              <Label htmlFor="title">Título</Label>
              <Input
                id="title"
                value={title}
                maxLength={200}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="Resumo em poucas palavras"
                aria-invalid={invalid(title)}
              />
            </div>

            <div className="space-y-2">
              <Label htmlFor="description">Descrição</Label>
              <Textarea
                id="description"
                rows={7}
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                placeholder={category ? HINTS[category] : 'Descreva o que você precisa'}
                aria-invalid={invalid(description)}
              />
            </div>

            <div className="space-y-2">
              <Label>Anexos</Label>
              <FilePicker files={files} onChange={setFiles} />
            </div>

            {submitted && (!title.trim() || !description.trim() || !category || missingDepartment) && (
              <p className="text-sm text-destructive">
                Preencha {chooseDepartment ? 'setor, ' : ''}categoria, título e descrição.
              </p>
            )}

            <div className="flex justify-end gap-2 border-t pt-4">
              <Button type="button" variant="outline" asChild>
                <Link to="/tickets">Cancelar</Link>
              </Button>
              <Button type="submit" disabled={create.isPending}>
                {create.isPending && <Loader2 className="animate-spin" />}
                Abrir chamado
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>
    </div>
  )
}
