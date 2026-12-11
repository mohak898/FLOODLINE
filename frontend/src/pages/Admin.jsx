import { useState } from 'react'

export default function Admin() {
  const [token, setToken] = useState(sessionStorage.getItem('floodline_admin_token') || '')
  const [status, setStatus] = useState('')

  const saveToken = (val) => {
    setToken(val)
    sessionStorage.setItem('floodline_admin_token', val)
  }

  const trigger = async (scenario) => {
    const res = await fetch('/api/demo/scenario', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-Admin-Token': token },
      body: JSON.stringify({ scenario }),
    })
    setStatus(res.ok ? `Scenario '${scenario}' triggered.` : `Failed (${res.status})`)
  }

  return (
    <div className="p-4 lg:p-6 max-w-3xl mx-auto space-y-6">
      <h1 className="text-lg font-semibold">Admin &amp; Demo Controls</h1>
      <div className="rounded border border-[#1F2A44] bg-[#111A2E] p-4 space-y-2 text-xs">
        <label className="block text-[#8A97B5]">Admin Token (X-Admin-Token)</label>
        <input
          type="password"
          value={token}
          onChange={(e) => saveToken(e.target.value)}
          placeholder="Enter ADMIN_TOKEN"
          className="w-full rounded border border-[#1F2A44] bg-[#0B1220] px-3 py-1.5"
        />
      </div>

      <div className="rounded border border-[#1F2A44] bg-[#111A2E] p-4 space-y-3">
        <div className="text-xs font-medium text-[#8A97B5]">Simulator Scenarios</div>
        <div className="flex flex-wrap gap-2">
          {['rain_surge', 'blockage', 'cloudburst', 'clear', 'reset'].map((sc) => (
            <button
              key={sc}
              onClick={() => trigger(sc)}
              className="rounded border border-[#1F2A44] bg-[#0B1220] px-3 py-1.5 text-xs font-medium hover:border-[#38BDF8]"
            >
              {sc}
            </button>
          ))}
        </div>
        {status && <div className="text-xs text-[#38BDF8]">{status}</div>}
      </div>
    </div>
  )
}
