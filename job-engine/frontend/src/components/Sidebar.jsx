import { useState, useEffect } from 'react'
import { api } from '../api'

const navItems = [
  { id: 'dashboard', label: 'Dashboard', icon: '⬛' },
  { id: 'jobs', label: 'Jobs', icon: '🔍' },
  { id: 'applications', label: 'Applications', icon: '📋' },
  { id: 'analytics', label: 'Analytics', icon: '📊' },
]

export default function Sidebar({ currentPage, onNavigate, candidateId }) {
  const [stats, setStats] = useState(null)

  useEffect(() => {
    api.systemStats().then(setStats).catch(() => {})
  }, [])

  return (
    <aside className="w-56 bg-gray-900 border-r border-gray-800 flex flex-col">
      <div className="p-4 border-b border-gray-800">
        <h1 className="text-sm font-bold text-blue-400 uppercase tracking-widest">Job Engine</h1>
        <p className="text-xs text-gray-500 mt-0.5">Autonomous · FOSS</p>
      </div>

      <nav className="flex-1 p-3 space-y-1">
        {navItems.map(item => (
          <button
            key={item.id}
            onClick={() => onNavigate(item.id)}
            className={`w-full text-left px-3 py-2 rounded text-sm flex items-center gap-2 transition-colors ${
              currentPage === item.id
                ? 'bg-blue-600 text-white'
                : 'text-gray-400 hover:text-white hover:bg-gray-800'
            }`}
          >
            <span className="text-base">{item.icon}</span>
            {item.label}
          </button>
        ))}
      </nav>

      {stats && (
        <div className="p-3 border-t border-gray-800 space-y-1">
          <div className="text-xs text-gray-500 uppercase tracking-wider mb-2">System</div>
          <div className="flex justify-between text-xs">
            <span className="text-gray-400">Jobs indexed</span>
            <span className="text-gray-200 font-mono">{stats.total_jobs?.toLocaleString()}</span>
          </div>
          <div className="flex justify-between text-xs">
            <span className="text-gray-400">Applications</span>
            <span className="text-gray-200 font-mono">{stats.total_applications?.toLocaleString()}</span>
          </div>
        </div>
      )}

      <div className="p-3 border-t border-gray-800">
        <div className="text-xs text-gray-600">Candidate #{candidateId}</div>
      </div>
    </aside>
  )
}
