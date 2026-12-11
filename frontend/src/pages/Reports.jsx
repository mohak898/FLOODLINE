import { useEffect, useState } from 'react'
import SimBadge from '../components/SimBadge'

export default function Reports() {
  const [reports, setReports] = useState([])
  const [lat, setLat] = useState('12.9716')
  const [lng, setLng] = useState('77.5946')
  const [description, setDescription] = useState('')
  const [photo, setPhoto] = useState(null)
  const [msg, setMsg] = useState('')

  const load = async () => {
    const res = await fetch('/api/reports')
    if (res.ok) setReports(await res.json())
  }

  useEffect(() => {
    load()
  }, [])

  const submit = async (e) => {
    e.preventDefault()
    const fd = new FormData()
    fd.append('lat', lat)
    fd.append('lng', lng)
    fd.append('description', description)
    if (photo) fd.append('photo', photo)
    const res = await fetch('/api/reports', { method: 'POST', body: fd })
    if (res.ok) {
      setDescription('')
      setPhoto(null)
      setMsg('Report submitted.')
      load()
    } else {
      setMsg(`Error ${res.status}`)
    }
  }

  const reopen = async (id) => {
    await fetch(`/api/reports/${id}/reopen`, { method: 'POST' })
    load()
  }

  return (
    <div className="p-4 lg:p-6 max-w-4xl mx-auto space-y-6">
      <h1 className="text-lg font-semibold">Citizen Drain Reports</h1>

      <form onSubmit={submit} className="rounded border border-[#1F2A44] bg-[#111A2E] p-4 space-y-3 text-xs">
        <div className="grid grid-cols-2 gap-3">
          <input
            value={lat}
            onChange={(e) => setLat(e.target.value)}
            placeholder="Latitude"
            className="rounded border border-[#1F2A44] bg-[#0B1220] px-2.5 py-1.5"
          />
          <input
            value={lng}
            onChange={(e) => setLng(e.target.value)}
            placeholder="Longitude"
            className="rounded border border-[#1F2A44] bg-[#0B1220] px-2.5 py-1.5"
          />
        </div>
        <textarea
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          required
          placeholder="Describe the blocked drain or waterlogging..."
          className="w-full rounded border border-[#1F2A44] bg-[#0B1220] px-2.5 py-1.5"
          rows={2}
        />
        <div className="flex flex-wrap items-center justify-between gap-2">
          <input
            type="file"
            accept="image/jpeg,image/png,image/webp"
            capture="environment"
            onChange={(e) => setPhoto(e.target.files?.[0] || null)}
          />
          <button type="submit" className="rounded bg-[#38BDF8] px-3 py-1.5 font-semibold text-[#0B1220]">
            Submit Report
          </button>
        </div>
        {msg && <div className="text-[#22C55E]">{msg}</div>}
      </form>

      <div className="space-y-2">
        {reports.map((r) => (
          <div key={r.id} className="rounded border border-[#1F2A44] bg-[#111A2E] p-3 text-xs flex items-center justify-between gap-3">
            <div className="space-y-1">
              <div className="flex items-center gap-2">
                <span className="font-semibold uppercase">{r.status}</span>
                <SimBadge isSimulated={r.is_simulated} />
                {r.reopened_count > 0 && (
                  <span className="text-[#F59E0B]">Reopened {r.reopened_count}x</span>
                )}
              </div>
              <p className="text-[#E6EBF5]">{r.description}</p>
            </div>
            {r.status === 'resolved' && (
              <button
                onClick={() => reopen(r.id)}
                className="rounded border border-[#F59E0B] px-2.5 py-1 text-[#F59E0B]"
              >
                Reopen
              </button>
            )}
          </div>
        ))}
      </div>
    </div>
  )
}
