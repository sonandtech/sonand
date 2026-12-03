import { useEffect, useState } from 'react'
import { Loader2, Plus, X } from 'lucide-react'
import { toast } from 'sonner'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Skeleton } from '@/components/ui/skeleton'
import { Switch } from '@/components/ui/switch'
import { cn } from '@/lib/utils'
import { useSaveSlaConfig, useSlaConfig } from '@/modules/tickets/api'
import { PRIORITY_LABEL, WEEKDAYS } from '@/modules/tickets/labels'
import type { SlaConfig } from '@/modules/tickets/types'

const toHours = (min: number) => String(Math.round((min / 60) * 100) / 100).replace('.', ',')
const toMinutes = (h: string) => Math.round(Number(h.replace(',', '.')) * 60)
const hhmm = (t: string) => t.slice(0, 5)

export function SlaSettingsPage() {
  const { data, isLoading } = useSlaConfig()
  const save = useSaveSlaConfig()
  const [cfg, setCfg] = useState<SlaConfig | null>(null)
  const [hours, setHours] = useState<Record<string, { fr: string; res: string }>>({})
  const [newHoliday, setNewHoliday] = useState('')

  useEffect(() => {
    if (!data) return
    // eslint-disable-next-line react-hooks/set-state-in-effect -- inicializa o formulário com o que veio da API
    setCfg(data)
    setHours(
      Object.fromEntries(
        data.policies.map((p) => [p.priority, { fr: toHours(p.first_response_minutes), res: toHours(p.resolution_minutes) }]),
      ),
    )
  }, [data])

  if (isLoading || !cfg) return <Skeleton className="h-64 w-full" />

  const update = (patch: Partial<SlaConfig>) => setCfg({ ...cfg, ...patch })
  const toggleDay = (d: number) =>
    update({ workdays: cfg.workdays.includes(d) ? cfg.workdays.filter((x) => x !== d) : [...cfg.workdays, d].sort() })

  const submit = () => {
    const policies = cfg.policies.map((p) => ({
      priority: p.priority,
      first_response_minutes: toMinutes(hours[p.priority].fr),
      resolution_minutes: toMinutes(hours[p.priority].res),
    }))
    if (policies.some((p) => !(p.first_response_minutes > 0) || !(p.resolution_minutes > 0))) {
      toast.error('Informe prazos maiores que zero')
      return
    }
    save.mutate(
      { ...cfg, policies, business_start: hhmm(cfg.business_start), business_end: hhmm(cfg.business_end) },
      { onSuccess: () => toast.success('Configuração de SLA salva'), onError: (e) => toast.error(e.message) },
    )
  }

  return (
    <div className="max-w-3xl space-y-5">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">SLA</h1>
        <p className="text-sm text-muted-foreground">
          Prazos por prioridade, contados em horário útil. Alterações valem para chamados novos e mudanças de prioridade.
        </p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Prazos por prioridade</CardTitle>
          <CardDescription>Em horas úteis. Ex.: 1,5 = 1h30.</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-[1fr_1fr_1fr] items-center gap-x-4 gap-y-3 text-sm">
            <span className="text-xs font-medium text-muted-foreground uppercase">Prioridade</span>
            <span className="text-xs font-medium text-muted-foreground uppercase">1ª resposta (h)</span>
            <span className="text-xs font-medium text-muted-foreground uppercase">Resolução (h)</span>
            {[...cfg.policies].reverse().map((p) => (
              <div key={p.priority} className="contents">
                <span className="font-medium">{PRIORITY_LABEL[p.priority]}</span>
                <Input
                  inputMode="decimal"
                  aria-label={`1ª resposta ${PRIORITY_LABEL[p.priority]}`}
                  value={hours[p.priority]?.fr ?? ''}
                  onChange={(e) => setHours({ ...hours, [p.priority]: { ...hours[p.priority], fr: e.target.value } })}
                />
                <Input
                  inputMode="decimal"
                  aria-label={`Resolução ${PRIORITY_LABEL[p.priority]}`}
                  value={hours[p.priority]?.res ?? ''}
                  onChange={(e) => setHours({ ...hours, [p.priority]: { ...hours[p.priority], res: e.target.value } })}
                />
              </div>
            ))}
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Expediente</CardTitle>
          <CardDescription>Fora do expediente, em fins de semana e feriados o relógio do SLA não corre.</CardDescription>
        </CardHeader>
        <CardContent className="space-y-5">
          <div className="flex items-center gap-3">
            <Switch id="always-on" checked={cfg.always_on} onCheckedChange={(v) => update({ always_on: v })} />
            <Label htmlFor="always-on">Atendimento 24x7 (ignora expediente e feriados)</Label>
          </div>
          <fieldset disabled={cfg.always_on} className={cn('space-y-5', cfg.always_on && 'opacity-50')}>
            <div className="flex flex-wrap gap-4">
              <div className="space-y-2">
                <Label htmlFor="start">Início</Label>
                <Input id="start" type="time" className="w-32" value={hhmm(cfg.business_start)} onChange={(e) => update({ business_start: e.target.value })} />
              </div>
              <div className="space-y-2">
                <Label htmlFor="end">Fim</Label>
                <Input id="end" type="time" className="w-32" value={hhmm(cfg.business_end)} onChange={(e) => update({ business_end: e.target.value })} />
              </div>
            </div>
            <div className="space-y-2">
              <Label>Dias úteis</Label>
              <div className="flex flex-wrap gap-1.5">
                {WEEKDAYS.map((name, d) => (
                  <button
                    key={d}
                    type="button"
                    aria-pressed={cfg.workdays.includes(d)}
                    onClick={() => toggleDay(d)}
                    className={cn(
                      'h-9 w-12 rounded-md border text-sm font-medium transition-colors',
                      cfg.workdays.includes(d) ? 'border-primary bg-primary text-primary-foreground' : 'bg-card hover:bg-accent',
                    )}
                  >
                    {name}
                  </button>
                ))}
              </div>
            </div>
            <div className="space-y-2">
              <Label htmlFor="holiday">Feriados</Label>
              <div className="flex gap-2">
                <Input id="holiday" type="date" className="w-44" value={newHoliday} onChange={(e) => setNewHoliday(e.target.value)} />
                <Button
                  type="button"
                  variant="outline"
                  disabled={!newHoliday}
                  onClick={() => {
                    update({ holidays: [...new Set([...cfg.holidays, newHoliday])].sort() })
                    setNewHoliday('')
                  }}
                >
                  <Plus /> Adicionar
                </Button>
              </div>
              {cfg.holidays.length > 0 && (
                <ul className="flex flex-wrap gap-2 pt-1">
                  {cfg.holidays.map((h) => (
                    <li key={h} className="inline-flex items-center gap-1.5 rounded-md border bg-muted/50 py-1 pr-1 pl-2.5 text-sm">
                      {h.split('-').reverse().join('/')}
                      <button
                        type="button"
                        aria-label={`Remover ${h}`}
                        onClick={() => update({ holidays: cfg.holidays.filter((x) => x !== h) })}
                        className="rounded p-0.5 text-muted-foreground hover:bg-background hover:text-foreground"
                      >
                        <X className="size-3.5" />
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </fieldset>
        </CardContent>
      </Card>

      <div className="flex justify-end">
        <Button onClick={submit} disabled={save.isPending || (!cfg.always_on && cfg.workdays.length === 0)}>
          {save.isPending && <Loader2 className="animate-spin" />}
          Salvar
        </Button>
      </div>
    </div>
  )
}
