import { Button } from 'antd'
import { useState } from 'react'

interface Day {
  date: string
  count: number
}

// Drawn in a fixed coordinate space and scaled to the card's width.
const W = 640
const H = 220
const M = { top: 22, right: 8, bottom: 28, left: 30 }
const PLOT_W = W - M.left - M.right
const PLOT_H = H - M.top - M.bottom

const shortDay = (date: string) => `${date.slice(8, 10)}/${date.slice(5, 7)}`
const fullDay = (date: string) => `${date.slice(8, 10)}/${date.slice(5, 7)}/${date.slice(0, 4)}`

/** A clean axis top and step for small counts: 1, 2, 5, 10, 20, 50… */
function axis(max: number): { top: number; step: number } {
  const target = Math.max(max, 1) / 4
  const magnitude = 10 ** Math.floor(Math.log10(target))
  const step = [1, 2, 5, 10].map((m) => m * magnitude).find((s) => s >= target) ?? 10 * magnitude
  const rounded = Math.max(1, Math.round(step))
  return { top: Math.max(rounded, Math.ceil(max / rounded) * rounded), step: rounded }
}

// A column with a 4px rounded top and a square foot on the baseline.
function columnPath(x: number, width: number, top: number, base: number): string {
  const r = Math.min(4, width / 2, base - top)
  return `M${x},${base} L${x},${top + r} Q${x},${top} ${x + r},${top} L${x + width - r},${top} Q${x + width},${top} ${x + width},${top + r} L${x + width},${base} Z`
}

/** Cases per day: one series of columns, a tooltip per column, and the same figures as a table. */
export function DailyColumns({ days }: { days: Day[] }) {
  const [active, setActive] = useState<number | null>(null)
  const [showTable, setShowTable] = useState(false)
  const max = Math.max(0, ...days.map((d) => d.count))
  const { top, step } = axis(max)
  const band = PLOT_W / days.length
  const barWidth = Math.min(24, band * 0.6)
  const y = (value: number) => M.top + PLOT_H - (value / top) * PLOT_H
  const base = y(0)
  const peak = max > 0 ? days.findIndex((d) => d.count === max) : -1
  const ticks = Array.from({ length: top / step + 1 }, (_, i) => i * step)
  const shown = active === null ? null : days[active]

  return (
    <>
      <div className="daily-chart" role="group" aria-label="Số trường hợp theo ngày, 14 ngày gần nhất">
        <svg viewBox={`0 0 ${W} ${H}`} className="daily-svg">
          <g aria-hidden="true">
            {ticks.map((tick) => (
              <g key={tick}>
                <line x1={M.left} x2={W - M.right} y1={y(tick)} y2={y(tick)} className="chart-grid" vectorEffect="non-scaling-stroke" />
                <text x={M.left - 8} y={y(tick)} className="chart-tick" textAnchor="end" dominantBaseline="middle">
                  {tick}
                </text>
              </g>
            ))}
            {days.map((day, i) => {
              const x = M.left + band * i + (band - barWidth) / 2
              const showLabel = i % 2 === days.length % 2 || i === days.length - 1
              return (
                <g key={day.date}>
                  {day.count > 0 && (
                    <path d={columnPath(x, barWidth, y(day.count), base)} className={i === active ? 'chart-column active' : 'chart-column'} />
                  )}
                  {i === peak && (
                    <text x={x + barWidth / 2} y={y(day.count) - 6} className="chart-value" textAnchor="middle">
                      {day.count}
                    </text>
                  )}
                  {showLabel && (
                    <text x={M.left + band * (i + 0.5)} y={H - 8} className="chart-tick" textAnchor="middle">
                      {shortDay(day.date)}
                    </text>
                  )}
                </g>
              )
            })}
          </g>
          {days.map((day, i) => (
            <rect
              key={day.date}
              x={M.left + band * i}
              y={M.top}
              width={band}
              height={PLOT_H}
              className="chart-hit"
              role="button"
              tabIndex={0}
              aria-label={`${fullDay(day.date)}: ${day.count} trường hợp`}
              onPointerEnter={() => setActive(i)}
              onPointerLeave={() => setActive(null)}
              onFocus={() => setActive(i)}
              onBlur={() => setActive(null)}
            />
          ))}
        </svg>
        {shown && active !== null && (
          <div
            className="chart-tooltip"
            role="tooltip"
            style={{ left: `${((M.left + band * (active + 0.5)) / W) * 100}%`, top: `${(y(shown.count) / H) * 100}%` }}
          >
            <strong>{shown.count} trường hợp</strong>
            <span>{fullDay(shown.date)}</span>
          </div>
        )}
      </div>
      <Button type="link" size="small" className="table-toggle" onClick={() => setShowTable((value) => !value)}>
        {showTable ? 'Ẩn bảng' : 'Xem dạng bảng'}
      </Button>
      {showTable && (
        <table className="figure-table" aria-label="Số trường hợp theo ngày">
          <thead>
            <tr>
              <th>Ngày</th>
              <th>Số trường hợp</th>
            </tr>
          </thead>
          <tbody>
            {days.map((day) => (
              <tr key={day.date}>
                <td>{fullDay(day.date)}</td>
                <td>{day.count}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </>
  )
}
