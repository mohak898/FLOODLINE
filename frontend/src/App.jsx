import { Link, Route, Routes } from 'react-router-dom'
import CommandCenter from './pages/CommandCenter'
import NodeDetail from './pages/NodeDetail'
import WorkOrders from './pages/WorkOrders'
import Reports from './pages/Reports'
import Public from './pages/Public'
import Admin from './pages/Admin'

export default function App() {
  return (
    <div className="min-h-screen bg-[#0B1220] text-[#E6EBF5]">
      <header className="flex items-center justify-between border-b border-[#1F2A44] bg-[#111A2E] px-4 py-2.5">
        <div className="flex items-center gap-6">
          <Link to="/" className="font-bold tracking-tight text-[#38BDF8]">
            FLOODLINE
          </Link>
          <nav className="flex items-center gap-4 text-xs text-[#8A97B5]">
            <Link to="/" className="hover:text-[#E6EBF5]">Command Center</Link>
            <Link to="/workorders" className="hover:text-[#E6EBF5]">Work Orders</Link>
            <Link to="/reports" className="hover:text-[#E6EBF5]">Reports</Link>
            <Link to="/public" className="hover:text-[#E6EBF5]">Public</Link>
            <Link to="/admin" className="hover:text-[#E6EBF5]">Admin</Link>
          </nav>
        </div>
        <span className="text-xs text-[#8A97B5]">Bengaluru Demo</span>
      </header>
      <Routes>
        <Route path="/" element={<CommandCenter />} />
        <Route path="/node/:id" element={<NodeDetail />} />
        <Route path="/workorders" element={<WorkOrders />} />
        <Route path="/reports" element={<Reports />} />
        <Route path="/public" element={<Public />} />
        <Route path="/admin" element={<Admin />} />
      </Routes>
    </div>
  )
}
