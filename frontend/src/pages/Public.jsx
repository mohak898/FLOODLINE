import { useEffect, useState } from 'react'
import SimBadge from '../components/SimBadge'

export default function Public() {
  const [stats, setStats] = useState(null)

  useEffect(() => {
    fetch('/api/public/stats').then((r) => (r.ok ? r.json() : null)).then(setStats)
  }, [])

  if (!stats) return <div className="p-6 text-sm text-[#8A97B5]">Loading public transparency stats...</div>

  return (
    <div className="p-4 lg:p-6 max-w-5xl mx-auto space-y-6">
      <h1 className="text-lg font-semibold">Public Transparency</h1>
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        <div className="rounded border border-[#1F2A44] bg-[#111A2E] p-3">
          <div className="text-xs text-[#8A97B5]">Total Alerts</div>
          <div className="mt-1 text-xl font-semibold">{stats.alerts_total}</div>
        </div>
        <div className="rounded border border-[#1F2A44] bg-[#111A2E] p-3">
          <div className="text-xs text-[#8A97B5]">Verified Rate</div>
          <div className="mt-1 text-xl font-semibold">{Math.round(stats.verified_rate * 100)}%</div>
        </div>
        <div className="rounded border border-[#1F2A44] bg-[#111A2E] p-3">
          <div className="text-xs text-[#8A97B5]">Median Time to Verify</div>
          <div className="mt-1 text-xl font-semibold">
            {stats.median_minutes_to_verified != null ? `${stats.median_minutes_to_verified} min` : '—'}
          </div>
        </div>
        <div className="rounded border border-[#1F2A44] bg-[#111A2E] p-3">
          <div className="text-xs text-[#8A97B5]">Reopened Reports</div>
          <div className="mt-1 text-xl font-semibold">{stats.reopened_reports}</div>
        </div>
      </div>

      <div className="space-y-2">
        <h2 className="text-sm font-medium text-[#8A97B5]">Latest Verified Work Orders</h2>
        {stats.latest_verified.map((w) => (
          <div key={w.id} className="rounded border border-[#1F2A44] bg-[#111A2E] p-3 text-xs flex items-center justify-between">
            <div className="flex items-center gap-2">
              <span className="font-semibold">{w.title}</span>
              <SimBadge isSimulated={w.is_simulated} />
            </div>
            <span className="text-[#22C55E] uppercase font-semibold">{w.method}</span>
          </div>
        ))}
      </div>
    </div>
  )
}
