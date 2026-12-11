import { useEffect, useState } from 'react'
import { MapContainer, TileLayer, Marker, Popup, GeoJSON } from 'react-leaflet'
import L from 'leaflet'
import { Link } from 'react-router-dom'
import { statusColor } from '../lib/format'
import StatusPill from '../components/StatusPill'
import SimBadge from '../components/SimBadge'

const TILE_URL =
  import.meta.env.VITE_MAP_TILE_URL ||
  'https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png'

function makeNodeIcon(state, isSimulated) {
  const color = statusColor(state)
  const border = isSimulated ? '2px dashed #E6EBF5' : '2px solid #FFFFFF'
  return L.divIcon({
    className: '',
    html: `<div style="width:16px;height:16px;border-radius:50%;background:${color};border:${border};box-shadow:0 0 8px ${color}88;"></div>`,
    iconSize: [16, 16],
    iconAnchor: [8, 8],
  })
}

function patchStyle(feature) {
  const kind = feature?.properties?.kind
  if (kind === 'core') {
    return { color: '#EF4444', fillColor: '#EF4444', fillOpacity: 0.45, weight: 2 }
  }
  if (kind === 'impact') {
    return { color: '#F97316', fillColor: '#F97316', fillOpacity: 0.25, weight: 1.5 }
  }
  return { color: '#F59E0B', fillColor: '#F59E0B', fillOpacity: 0.2, weight: 1.5 }
}

export default function CommandCenter() {
  const [mapState, setMapState] = useState({ nodes: [], patches: null, affected: [] })
  const [alerts, setAlerts] = useState([])
  const [tab, setTab] = useState('alerts')
  const [showNodes, setShowNodes] = useState(true)
  const [showPatches, setShowPatches] = useState(true)

  useEffect(() => {
    let active = true
    const load = async () => {
      try {
        const [mRes, aRes] = await Promise.all([fetch('/api/map/state'), fetch('/api/alerts?status=active')])
        if (mRes.ok && active) setMapState(await mRes.json())
        if (aRes.ok && active) setAlerts(await aRes.json())
      } catch {
        // ignore transient fetch errors
      }
    }
    load()
    const id = setInterval(load, 2000)
    return () => {
      active = false
      clearInterval(id)
    }
  }, [])

  return (
    <div className="flex h-[calc(100vh-52px)] flex-col lg:flex-row">
      <div className="relative flex-1 min-h-[400px]">
        <MapContainer center={[12.9716, 77.5946]} zoom={12} className="h-full w-full">
          <TileLayer
            url={TILE_URL}
            attribution="&copy; OpenStreetMap contributors &copy; CARTO"
          />
          {showPatches && mapState.patches && (
            <GeoJSON
              key={JSON.stringify(mapState.patches.features?.length || 0)}
              data={mapState.patches}
              style={patchStyle}
            />
          )}
          {showNodes &&
            mapState.nodes.map((n) => (
              <Marker key={n.id} position={[n.lat, n.lng]} icon={makeNodeIcon(n.state, n.is_simulated)}>
                <Popup>
                  <div className="min-w-[200px] text-xs text-slate-900 space-y-1.5">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold">{n.name}</span>
                      <span className="uppercase text-[10px] font-bold">
                        {n.is_simulated ? 'SIMULATED' : 'REAL'}
                      </span>
                    </div>
                    <div>State: <strong>{n.state}</strong></div>
                    <p className="text-slate-600">{n.explanation}</p>
                    <Link to={`/node/${n.id}`} className="inline-block text-blue-600 underline">
                      Open Node Detail
                    </Link>
                  </div>
                </Popup>
              </Marker>
            ))}
        </MapContainer>

        <div className="absolute bottom-3 left-3 z-[1000] rounded border border-[#1F2A44] bg-[#111A2E]/90 p-2.5 text-xs space-y-1.5">
          <div className="flex items-center gap-3">
            <label className="flex items-center gap-1 cursor-pointer">
              <input type="checkbox" checked={showNodes} onChange={(e) => setShowNodes(e.target.checked)} />
              Nodes
            </label>
            <label className="flex items-center gap-1 cursor-pointer">
              <input type="checkbox" checked={showPatches} onChange={(e) => setShowPatches(e.target.checked)} />
              Patches
            </label>
          </div>
          <div className="text-[10px] text-[#8A97B5] max-w-xs">
            Indicative impact zone from a simple heuristic. Not an inundation forecast.
          </div>
        </div>
      </div>

      <div className="w-full lg:w-[380px] border-l border-[#1F2A44] bg-[#111A2E] flex flex-col">
        <div className="flex border-b border-[#1F2A44] text-xs font-medium">
          <button
            onClick={() => setTab('alerts')}
            className={`flex-1 py-2.5 ${tab === 'alerts' ? 'border-b-2 border-[#38BDF8] text-[#E6EBF5]' : 'text-[#8A97B5]'}`}
          >
            Alerts ({alerts.length})
          </button>
          <button
            onClick={() => setTab('affected')}
            className={`flex-1 py-2.5 ${tab === 'affected' ? 'border-b-2 border-[#38BDF8] text-[#E6EBF5]' : 'text-[#8A97B5]'}`}
          >
            Affected ({mapState.affected?.length || 0})
          </button>
        </div>

        <div className="flex-1 overflow-y-auto p-3 space-y-2">
          {tab === 'alerts' && (
            alerts.length === 0 ? (
              <p className="text-xs text-[#8A97B5] py-6 text-center">No active alerts.</p>
            ) : (
              alerts.map((a) => (
                <div key={a.id} className="rounded border border-[#1F2A44] bg-[#0B1220] p-2.5 text-xs space-y-1">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold truncate">{a.title}</span>
                    <StatusPill state={a.level} />
                  </div>
                  <p className="text-[#8A97B5]">{a.detail?.explanation}</p>
                </div>
              ))
            )
          )}

          {tab === 'affected' && (
            (mapState.affected || []).length === 0 ? (
              <p className="text-xs text-[#8A97B5] py-6 text-center">No affected areas.</p>
            ) : (
              mapState.affected.map((item) => (
                <div key={item.node_id} className="rounded border border-[#1F2A44] bg-[#0B1220] p-2.5 text-xs space-y-1.5">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold">{item.node_name}</span>
                    <StatusPill state={item.level} />
                  </div>
                  <div className="flex flex-wrap gap-1">
                    {item.areas.map((ar) => (
                      <span key={ar.id} className="rounded bg-[#1F2A44] px-1.5 py-0.5 text-[10px]">
                        {ar.name} ({ar.zone})
                      </span>
                    ))}
                  </div>
                </div>
              ))
            )
          )}
        </div>
      </div>
    </div>
  )
}
