import { useEffect, useState } from 'react'
import SimBadge from '../components/SimBadge'

export default function WorkOrders() {
  const [orders, setOrders] = useState([])
  const [loading, setLoading] = useState(true)

  const load = async () => {
    try {
      const res = await fetch('/api/workorders')
      if (res.ok) setOrders(await res.json())
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
    const id = setInterval(load, 3000)
    return () => clearInterval(id)
  }, [])

  const markCleared = async (id) => {
    const token = sessionStorage.getItem('floodline_admin_token') || ''
    await fetch(`/api/workorders/${id}/mark-cleared`, {
      method: 'POST',
      headers: { 'X-Admin-Token': token },
    })
    load()
  }

  return (
    <div className="p-4 lg:p-6 max-w-6xl mx-auto space-y-4">
      <h1 className="text-lg font-semibold">Work Orders &amp; Hydraulic Verification</h1>
      {loading ? (
        <div className="text-sm text-[#8A97B5]">Loading work orders...</div>
      ) : orders.length === 0 ? (
        <div className="text-sm text-[#8A97B5]">No work orders yet.</div>
      ) : (
        <div className="overflow-x-auto rounded border border-[#1F2A44] bg-[#111A2E]">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-[#1F2A44] text-[#8A97B5]">
              <tr>
                <th className="p-3">Title</th>
                <th className="p-3">Node</th>
                <th className="p-3">Status</th>
                <th className="p-3">Verification</th>
                <th className="p-3">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#1F2A44]">
              {orders.map((wo) => (
                <tr key={wo.id}>
                  <td className="p-3 font-medium">
                    <div className="flex items-center gap-2">
                      <span>{wo.title}</span>
                      <SimBadge isSimulated={wo.is_simulated} />
                    </div>
                  </td>
                  <td className="p-3 text-[#8A97B5]">{wo.node_id || wo.drain_id || '—'}</td>
                  <td className="p-3 uppercase font-semibold">{wo.status}</td>
                  <td className="p-3 text-[#8A97B5]">
                    {wo.verification ? `${wo.verification.method} (z_after=${wo.verification.z_after})` : '—'}
                  </td>
                  <td className="p-3">
                    {wo.status !== 'verified' && wo.status !== 'cleared' && (
                      <button
                        onClick={() => markCleared(wo.id)}
                        className="rounded bg-[#22C55E] px-2.5 py-1 text-[11px] font-semibold text-[#0B1220]"
                      >
                        Mark Cleared
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
