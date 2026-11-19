interface Item {
  key: string
  label: string
  value: number
}

/** Horizontal bars for a few labelled counts, the value at each tip; one hue, so no legend. */
export function BarList({ label, items }: { label: string; items: Item[] }) {
  const max = Math.max(1, ...items.map((item) => item.value))
  return (
    <div className="bar-list" role="group" aria-label={label}>
      <div className="chart-subtitle">{label}</div>
      <ul>
        {items.map((item) => (
          <li key={item.key} aria-label={`${item.label}: ${item.value}`}>
            <div className="bar-label">{item.label}</div>
            <div className="bar-row">
              <span className="bar-fill" style={{ width: `${(item.value / max) * 100}%` }} />
              <span className="bar-value">{item.value}</span>
            </div>
          </li>
        ))}
      </ul>
    </div>
  )
}
