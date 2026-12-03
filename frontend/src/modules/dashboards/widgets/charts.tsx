import { useEffect, useRef, useState } from 'react'
import { cn } from '@/lib/utils'

type Point = { day: string; opened: number; resolved: number }

const SERIES = [
  { key: 'opened', label: 'Abertos', color: 'var(--chart-1)' },
  { key: 'resolved', label: 'Resolvidos', color: 'var(--chart-2)' },
] as const

const shortDay = (iso: string) => iso.slice(8, 10) + '/' + iso.slice(5, 7)

/** Escala do eixo Y com números redondos (0, 2, 4…). */
function niceMax(max: number): { top: number; step: number } {
  if (max <= 4) return { top: 4, step: 1 }
  const raw = max / 4
  const mag = 10 ** Math.floor(Math.log10(raw))
  const step = [1, 2, 5, 10].map((m) => m * mag).find((s) => s >= raw) ?? raw
  return { top: Math.ceil(max / step) * step, step }
}

function useWidth<T extends HTMLElement>() {
  const ref = useRef<T>(null)
  const [width, setWidth] = useState(0)
  useEffect(() => {
    const el = ref.current
    if (!el) return
    const ro = new ResizeObserver(([e]) => setWidth(e.contentRect.width))
    ro.observe(el)
    return () => ro.disconnect()
  }, [])
  return [ref, width] as const
}

/** Abertos x resolvidos por dia: duas linhas, um eixo, cruz + dica ao passar o mouse. */
export function TrendChart({ data, table }: { data: Point[]; table: boolean }) {
  const [ref, width] = useWidth<HTMLDivElement>()
  const [hover, setHover] = useState<number | null>(null)
  const H = 200
  const pad = { l: 32, r: 12, t: 12, b: 26 }
  const w = Math.max(width - pad.l - pad.r, 10)
  const h = H - pad.t - pad.b
  const { top, step } = niceMax(Math.max(1, ...data.map((d) => Math.max(d.opened, d.resolved))))
  const x = (i: number) => pad.l + (data.length <= 1 ? w / 2 : (i / (data.length - 1)) * w)
  const y = (v: number) => pad.t + h - (v / top) * h
  const ticks = Array.from({ length: Math.round(top / step) + 1 }, (_, i) => i * step)
  const labelEvery = Math.ceil(data.length / Math.max(2, Math.floor(w / 64)))

  if (table) {
    return (
      <div className="max-h-56 overflow-auto rounded-lg border">
        <table className="w-full text-sm">
          <thead className="sticky top-0 bg-muted text-xs text-muted-foreground">
            <tr>
              <th className="px-3 py-2 text-left font-medium">Dia</th>
              <th className="px-3 py-2 text-right font-medium">Abertos</th>
              <th className="px-3 py-2 text-right font-medium">Resolvidos</th>
            </tr>
          </thead>
          <tbody>
            {[...data].reverse().map((d) => (
              <tr key={d.day} className="border-t">
                <td className="px-3 py-1.5">{shortDay(d.day)}</td>
                <td className="px-3 py-1.5 text-right tabular-nums">{d.opened}</td>
                <td className="px-3 py-1.5 text-right tabular-nums">{d.resolved}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    )
  }

  const path = (key: 'opened' | 'resolved') => data.map((d, i) => `${i ? 'L' : 'M'}${x(i)},${y(d[key])}`).join('')
  const area = `${path('opened')}L${x(data.length - 1)},${y(0)}L${x(0)},${y(0)}Z`
  const hd = hover !== null ? data[hover] : null

  return (
    <div ref={ref} className="relative">
      <div className="mb-2 flex gap-4 text-xs text-muted-foreground" aria-hidden>
        {SERIES.map((s) => (
          <span key={s.key} className="inline-flex items-center gap-1.5">
            <span className="h-0.5 w-4 rounded-full" style={{ background: s.color }} />
            {s.label}
          </span>
        ))}
      </div>
      {width > 0 && (
        <svg
          width={width}
          height={H}
          role="img"
          aria-label={`Chamados abertos e resolvidos por dia nos últimos ${data.length} dias`}
          onPointerMove={(e) => {
            const rect = e.currentTarget.getBoundingClientRect()
            const px = e.clientX - rect.left - pad.l
            setHover(Math.min(data.length - 1, Math.max(0, Math.round((px / w) * (data.length - 1)))))
          }}
          onPointerLeave={() => setHover(null)}
          className="touch-none overflow-visible"
        >
          {ticks.map((t) => (
            <g key={t}>
              <line x1={pad.l} x2={pad.l + w} y1={y(t)} y2={y(t)} stroke="var(--chart-grid)" strokeWidth={1} />
              <text x={pad.l - 8} y={y(t)} dy="0.32em" textAnchor="end" className="fill-muted-foreground text-[11px] tabular-nums">
                {t}
              </text>
            </g>
          ))}
          {data.map((d, i) =>
            i % labelEvery === 0 || i === data.length - 1 ? (
              <text key={d.day} x={x(i)} y={H - 6} textAnchor="middle" className="fill-muted-foreground text-[11px]">
                {shortDay(d.day)}
              </text>
            ) : null,
          )}
          <path d={area} fill="var(--chart-1)" opacity={0.1} />
          {SERIES.map((s) => (
            <path
              key={s.key}
              d={path(s.key)}
              fill="none"
              stroke={s.color}
              strokeWidth={2}
              strokeLinejoin="round"
              strokeLinecap="round"
              pathLength={1}
              className="animate-[draw_0.9s_ease-out_both] [stroke-dasharray:1]"
            />
          ))}
          {hd && (
            <g>
              <line x1={x(hover!)} x2={x(hover!)} y1={pad.t} y2={pad.t + h} stroke="var(--muted-foreground)" strokeWidth={1} opacity={0.4} />
              {SERIES.map((s) => (
                <circle key={s.key} cx={x(hover!)} cy={y(hd[s.key])} r={4.5} fill={s.color} stroke="var(--card)" strokeWidth={2} />
              ))}
            </g>
          )}
        </svg>
      )}
      {hd && (
        <div
          className="pointer-events-none absolute top-8 z-10 min-w-32 animate-in rounded-lg border bg-popover px-3 py-2 text-xs shadow-lg fade-in-0 zoom-in-95"
          style={{ left: Math.min(Math.max(x(hover!) - 64, 0), Math.max(width - 140, 0)) }}
        >
          <div className="mb-1 font-medium text-heading">{shortDay(hd.day)}</div>
          {SERIES.map((s) => (
            <div key={s.key} className="flex items-center gap-2">
              <span className="size-2 rounded-full" style={{ background: s.color }} />
              <span className="flex-1 text-muted-foreground">{s.label}</span>
              <span className="font-semibold tabular-nums">{hd[s.key]}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

/** Barras horizontais de uma série só: rótulo à esquerda, valor na ponta. */
export function BarList({ rows, onPick }: { rows: { key: string; label: string; value: number }[]; onPick?: (key: string) => void }) {
  const max = Math.max(1, ...rows.map((r) => r.value))
  return (
    <ul className="space-y-2.5">
      {rows.map((r, i) => {
        const Comp = onPick ? 'button' : 'div'
        return (
          <li key={r.key}>
            <Comp
              type={onPick ? 'button' : undefined}
              onClick={onPick ? () => onPick(r.key) : undefined}
              className={cn('group grid w-full grid-cols-[minmax(0,9.5rem)_1fr] items-center gap-3 text-left text-sm', onPick && 'cursor-pointer')}
              title={`${r.label}: ${r.value}`}
            >
              <span className="truncate text-muted-foreground group-hover:text-foreground">{r.label}</span>
              <span className="flex items-center gap-2">
                <span
                  className="h-3 origin-left animate-[grow_0.7s_cubic-bezier(0.2,0.8,0.2,1)_both] rounded-r-[4px] bg-chart-1 transition-[filter] group-hover:brightness-110"
                  style={{ width: `${(r.value / max) * 85}%`, minWidth: r.value ? 4 : 0, animationDelay: `${i * 60}ms` }}
                />
                <span className="text-xs font-semibold tabular-nums">{r.value}</span>
              </span>
            </Comp>
          </li>
        )
      })}
    </ul>
  )
}
