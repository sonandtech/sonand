import type { ItemCategory, MovementKind } from './types'

export const CATEGORY_LABEL: Record<ItemCategory, string> = {
  computer: 'Computadores',
  monitor: 'Monitores',
  peripheral: 'Periféricos',
  phone: 'Celulares e telefonia',
  network: 'Rede',
  component: 'Peças e componentes',
  consumable: 'Consumíveis',
  other: 'Outros',
}

export const KIND_LABEL: Record<MovementKind, string> = {
  entry: 'Entrada',
  exit: 'Saída',
  adjustment: 'Ajuste de inventário',
}

export const CATEGORIES = Object.keys(CATEGORY_LABEL) as ItemCategory[]

/** "+3", "-1" ou "±0" para a coluna de variação. */
export function formatDelta(delta: number): string {
  return delta > 0 ? `+${delta}` : String(delta)
}
