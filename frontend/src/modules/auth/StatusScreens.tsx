import type { ReactNode } from 'react'
import { Ban, Building2 } from 'lucide-react'
import { Card, CardContent } from '@/components/ui/card'
import { AuthShell } from './AuthShell'

function Notice({ icon: Icon, title, children }: { icon: typeof Ban; title: string; children: ReactNode }) {
  return (
    <Card>
      <CardContent className="flex flex-col items-center gap-3 py-8 text-center">
        <span className="flex size-11 items-center justify-center rounded-full bg-muted">
          <Icon className="size-5 text-muted-foreground" />
        </span>
        <h1 className="text-lg font-semibold">{title}</h1>
        <div className="text-sm text-muted-foreground">{children}</div>
      </CardContent>
    </Card>
  )
}

export function SuspendedScreen({ company }: { company?: string | null }) {
  return (
    <AuthShell company={company}>
      <Notice icon={Ban} title="Acesso suspenso">
        O acesso desta empresa está temporariamente suspenso. Fale com a Sonand.
      </Notice>
    </AuthShell>
  )
}

export function NoTenantScreen() {
  return (
    <AuthShell>
      <Notice icon={Building2} title="Empresa não encontrada">
        Confira o endereço que você recebeu. Cada empresa acessa a central pelo seu próprio endereço.
      </Notice>
    </AuthShell>
  )
}
