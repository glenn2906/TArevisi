import { Link, useLocation } from 'react-router-dom'
import { Droplet, LineChart, Database, History, Info, Lock, Settings } from 'lucide-react'

export default function Sidebar() {
  const location = useLocation()

  const navItems = [
    { path: '/dashboard', label: 'Dashboard', icon: LineChart },
    { path: '/input', label: 'Data & Input', icon: Database },
    { path: '/history', label: 'Histori Sensor', icon: History },
    { path: '/about', label: 'Tentang', icon: Info },
    { path: '/login', label: 'Admin Login', icon: Lock },
    { path: '/admin', label: 'Admin Panel', icon: Settings },
  ]

  const isActive = (path) => location.pathname === path

  return (
    <aside className="w-64 bg-surface-container-lowest border-r border-outline-variant flex flex-col fixed h-full z-40 top-0 left-0">
      <div className="h-16 flex items-center px-6 border-b border-outline-variant">
        <Link to="/" className="flex items-center gap-2 text-primary-container font-semibold text-lg">
          <Droplet className="w-6 h-6 fill-current" />
          <span className="text-secondary font-bold">Smart Water</span>
        </Link>
      </div>

      <nav className="flex-1 overflow-y-auto py-6 px-4 space-y-2">
        {navItems.map((item) => {
          const active = isActive(item.path)
          return (
            <Link
              key={item.path}
              to={item.path}
              className={`flex items-center gap-3 px-4 py-3 rounded-md transition-colors ${
                active 
                  ? 'bg-primary-fixed text-primary font-semibold' 
                  : 'text-secondary hover:bg-surface-container hover:text-primary'
              }`}
            >
              <item.icon className={`w-5 h-5 ${active ? 'text-primary' : 'text-secondary'}`} />
              <span className="text-label-md">{item.label}</span>
            </Link>
          )
        })}
      </nav>

      <div className="p-4 border-t border-outline-variant">
        <div className="text-label-sm text-secondary bg-surface-container p-3 rounded-md">
          <p className="font-semibold text-on-surface mb-1">Status Sistem</p>
          <div className="flex items-center gap-2">
            <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse"></span>
            Online
          </div>
        </div>
      </div>
    </aside>
  )
}
