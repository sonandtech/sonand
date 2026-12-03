import { ArrowDown, ArrowUp, Minus } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { cn } from '@/lib/utils'
import { PRIORITY_LABEL, PRIORITY_STYLE, STATUS_LABEL, STATUS_STYLE } from '../labels'
import type { Priority, Status } from '../types'

export function StatusBadge({ status, className }: { status: Status; className?: string }) {
  return (
    <Badge variant="outline" className={cn(STATUS_STYLE[status], className)}>
      {STATUS_LABEL[status]}
    </Badge>
  )
}

const PRIORITY_ICON = { low: ArrowDown, medium: Minus, high: ArrowUp }

export function PriorityLabel({ priority }: { priority: Priority }) {
  const Icon = PRIORITY_ICON[priority]
  return (
    <span className={cn('inline-flex items-center gap-1 text-sm font-medium', PRIORITY_STYLE[priority])}>
      <Icon className="size-3.5" aria-hidden />
      {PRIORITY_LABEL[priority]}
    </span>
  )
}
