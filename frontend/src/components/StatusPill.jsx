import { statusColor } from '../lib/format'

export default function StatusPill({ state }) {
  const color = statusColor(state)
  const label = (state || 'no_data').replace('_', ' ')
  const pulse = state === 'critical' ? 'animate-pulse' : ''
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-medium uppercase tracking-wide ${pulse}`}
      style={{ backgroundColor: `${color}22`, color, border: `1px solid ${color}55` }}
    >
      <span className="h-1.5 w-1.5 rounded-full" style={{ backgroundColor: color }} />
      {label}
    </span>
  )
}
