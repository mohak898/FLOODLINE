import { useEffect, useState } from 'react'
import { useParams, Link } from 'react-router-dom'
import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  ReferenceLine,
  ReferenceArea,
} from 'recharts'
import StatusPill from '../components/StatusPill'
import SimBadge from '../components/SimBadge'

export default function NodeDetail() {
  const { id } = useParams()
  const [node, setNode] = useState(null)
  const [readings, setReadings] = useState([])
  const [msg, setMsg] = useState('')

  useEffect(() => {
    let active = true
    const load = async () => {
      try {
        const [nRes, rRes] = await Promise.all([
          fetch(`/api/nodes/${id}`),
          fetch(`/api/nodes/${id}/readings?minutes=5`),
        ])
        if (nRes.ok && active) setNode(await nRes.json())
        if (rRes.ok && active) {
          const rows = await rRes.json()
          setReadings(rows.slice(-300))
        }
      } catch {
        // ignore transient errors
      }
    }
    load()
    const timer = setInterval(load, 1000)
    return () => {
      active = false
      clearInterval(timer)
    }
  }, [id])

  const callBaseline = async (action) => {
    const token = sessionStorage.getItem('floodline_admin_token') || ''
    const res = await fetch(`/api/nodes/${id}/baseline/${action}`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'X-Admin-Token': token,
      },
      body: action === 'learn' ? JSON.stringify({ duration_s: 60 }) : undefined,
    })
    if (res.ok) {
      setMsg(action === 'learn' ? 'Baseline learning started (60s)...' : 'Baseline reset to default.')
    } else {
      setMsg(`Failed (${res.status}): check Admin token on /admin`)
    }
  }

  if (!node) {
    return <div className="p-6 text-sm text-[#8A97B5]">Loading node {id}...</div>
  }

  return (
    <div className="p-4 lg:p-6 max-w-6xl mx-auto space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#1F2A44] pb-3">
        <div className="flex items-center gap-3">
          <Link to="/" className="text-xs text-[#38BDF8] hover:underline">&larr; Map</Link>
          <h1 className="text-lg font-semibold">{node.name}</h1>
          <SimBadge isSimulated={node.is_simulated} />
          <StatusPill state={node.state} />
        </div>
        <div className="text-xs text-[#8A97B5]">
          Last seen: {node.last_seen_at ? new Date(node.last_seen_at).toLocaleTimeString() : 'no data'}
        </div>
      </div>

      <div className="rounded border border-[#1F2A44] bg-[#111A2E] p-3 text-sm">
        {node.explanation}
      </div>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        <div className="rounded border border-[#1F2A44] bg-[#111A2E] p-3">
          <div className="text-xs text-[#8A97B5]">Constriction</div>
          <div className="mt-1 text-xl font-semibold">{Math.round(node.constriction || 0)}%</div>
        </div>
        <div className="rounded border border-[#1F2A44] bg-[#111A2E] p-3">
          <div className="text-xs text-[#8A97B5]">ETA to Overflow</div>
          <div className="mt-1 text-xl font-semibold">
            {node.eta_s != null ? `${Math.round(node.eta_s / 60)} min` : '—'}
          </div>
        </div>
        <div className="rounded border border-[#1F2A44] bg-[#111A2E] p-3">
          <div className="text-xs text-[#8A97B5]">Flow Ratio (q2/q1)</div>
          <div className="mt-1 text-xl font-semibold">
            {node.flow_ratio != null ? node.flow_ratio.toFixed(2) : '—'}
          </div>
        </div>
        <div className="rounded border border-[#1F2A44] bg-[#111A2E] p-3">
          <div className="text-xs text-[#8A97B5]">Baseline ({node.baseline?.source})</div>
          <div className="mt-1 text-xs font-mono">
            a={node.baseline?.a?.toFixed(2)} b={node.baseline?.b?.toFixed(2)} &sigma;={node.baseline?.sigma?.toFixed(2)}
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="rounded border border-[#1F2A44] bg-[#111A2E] p-4">
          <div className="text-xs font-medium text-[#8A97B5] mb-2">Water Levels (cm) — Last 5 min</div>
          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={readings}>
                <XAxis dataKey="ts" hide />
                <YAxis stroke="#8A97B5" fontSize={11} />
                <Tooltip contentStyle={{ backgroundColor: '#0B1220', borderColor: '#1F2A44', fontSize: 12 }} />
                <Line type="monotone" dataKey="h1_cm" name="Upstream (h1)" stroke="#38BDF8" dot={false} isAnimationActive={false} />
                <Line type="monotone" dataKey="h2_cm" name="Downstream (h2)" stroke="#22C55E" dot={false} isAnimationActive={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded border border-[#1F2A44] bg-[#111A2E] p-4">
          <div className="text-xs font-medium text-[#8A97B5] mb-2">Residual z-score</div>
          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={readings}>
                <XAxis dataKey="ts" hide />
                <YAxis stroke="#8A97B5" fontSize={11} domain={[-2, 'auto']} />
                <Tooltip contentStyle={{ backgroundColor: '#0B1220', borderColor: '#1F2A44', fontSize: 12 }} />
                <ReferenceArea y1={-1.5} y2={1.5} fill="#22C55E" fillOpacity={0.08} />
                <ReferenceLine y={3.0} stroke="#F59E0B" strokeDasharray="3 3" />
                <ReferenceLine y={5.0} stroke="#EF4444" strokeDasharray="3 3" />
                <Line type="monotone" dataKey="z" name="z-score" stroke="#F97316" dot={false} isAnimationActive={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-3">
        <button
          onClick={() => callBaseline('learn')}
          className="rounded bg-[#38BDF8] px-3 py-1.5 text-xs font-semibold text-[#0B1220] hover:opacity-90"
        >
          Learn Baseline (60s)
        </button>
        <button
          onClick={() => callBaseline('reset')}
          className="rounded border border-[#1F2A44] px-3 py-1.5 text-xs text-[#E6EBF5] hover:bg-[#1F2A44]"
        >
          Reset Baseline
        </button>
        {msg && <span className="text-xs text-[#8A97B5]">{msg}</span>}
      </div>
    </div>
  )
}
