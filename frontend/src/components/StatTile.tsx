import { Link } from 'react-router'

interface Props {
  label: string
  value: string | number
  to?: string
}

/** One figure of the dashboard; its label opens the list behind it. */
export function StatTile({ label, value, to }: Props) {
  return (
    <div className="stat-tile" role="group" aria-label={label}>
      <div className="stat-label">{to ? <Link to={to}>{label}</Link> : label}</div>
      <div className="stat-value">{value}</div>
    </div>
  )
}
