import { useState, useEffect } from 'react'
import { api } from '../api'

const STATUS_CONFIG = {
  pending: { label: 'Pending', color: 'bg-gray-700 text-gray-300' },
  applied: { label: 'Applied', color: 'bg-blue-900 text-blue-300' },
  viewed: { label: 'Viewed', color: 'bg-cyan-900 text-cyan-300' },
  assessment: { label: 'Assessment', color: 'bg-yellow-900 text-yellow-300' },
  interview: { label: 'Interview', color: 'bg-green-900 text-green-300' },
  rejected: { label: 'Rejected', color: 'bg-red-900 text-red-300' },
  offer: { label: 'Offer', color: 'bg-purple-900 text-purple-300' },
  accepted: { label: 'Accepted', color: 'bg-emerald-900 text-emerald-300' },
}

const ALL_STATUSES = Object.keys(STATUS_CONFIG)

export default function Applications({ candidateId }) {
  const [applications, setApplications] = useState([])
  const [loading, setLoading] = useState(true)
  const [filterStatus, setFilterStatus] = useState('')
  const [editingId, setEditingId] = useState(null)

  const load = () => {
    setLoading(true)
    api.listApplications(candidateId)
      .then(data => setApplications(data || []))
      .catch(console.error)
      .finally(() => setLoading(false))
  }

  useEffect(() => { load() }, [candidateId])

  const updateStatus = async (id, status) => {
    try {
      await api.updateApplicationStatus(id, { status })
      setApplications(apps => apps.map(a => a.id === id ? { ...a, status } : a))
    } catch (e) {
      alert(`Error: ${e.message}`)
    }
    setEditingId(null)
  }

  const checkEmails = async () => {
    try {
      const res = await api.checkEmails(candidateId, 7)
      alert(`Found ${res.events_found} email events`)
      load()
    } catch (e) {
      alert(`Email check failed: ${e.message}`)
    }
  }

  const filtered = filterStatus ? applications.filter(a => a.status === filterStatus) : applications

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h2 className="text-lg font-semibold">Applications ({filtered.length})</h2>
        <div className="flex gap-2">
          <select
            value={filterStatus}
            onChange={e => setFilterStatus(e.target.value)}
            className="bg-gray-800 border border-gray-700 rounded px-3 py-1.5 text-sm"
          >
            <option value="">All Statuses</option>
            {ALL_STATUSES.map(s => (
              <option key={s} value={s}>{STATUS_CONFIG[s]?.label}</option>
            ))}
          </select>
          <button
            onClick={checkEmails}
            className="bg-gray-700 hover:bg-gray-600 text-sm px-3 py-1.5 rounded"
          >
            Check Emails
          </button>
          <button onClick={load} className="text-blue-400 hover:text-blue-300 text-sm px-2">
            Refresh
          </button>
        </div>
      </div>

      {loading && <div className="text-gray-500 text-sm">Loading…</div>}
      {!loading && filtered.length === 0 && (
        <div className="text-gray-500 text-sm">
          No applications yet. Generate documents from the Jobs page to create applications.
        </div>
      )}

      <div className="space-y-2">
        {filtered.map(app => {
          const statusCfg = STATUS_CONFIG[app.status] || STATUS_CONFIG.pending
          return (
            <div
              key={app.id}
              className="bg-gray-900 border border-gray-800 rounded-lg p-4 flex items-center gap-4"
            >
              <div className="flex-1 min-w-0">
                <div className="flex items-center gap-2">
                  <span className="font-medium text-gray-100">{app.title}</span>
                  <span className="text-gray-500">at</span>
                  <span className="font-medium text-blue-400">{app.company}</span>
                  {app.is_remote && <span className="text-xs text-green-500 bg-green-950 px-1.5 py-0.5 rounded">Remote</span>}
                </div>
                <div className="text-xs text-gray-500 mt-1 flex gap-4">
                  <span>{app.source}</span>
                  <span>{app.location}</span>
                  {app.applied_at && <span>Applied: {new Date(app.applied_at).toLocaleDateString()}</span>}
                  {app.resume_version && <span>Resume: {app.resume_version}</span>}
                </div>
                {app.notes && <div className="text-xs text-gray-400 mt-1 italic">{app.notes}</div>}
              </div>

              <div className="flex items-center gap-3 flex-shrink-0">
                <div className="text-right">
                  <div className="text-sm font-mono text-blue-400">{Math.round((app.match_score || 0) * 100)}%</div>
                  <div className="text-xs text-gray-500">match</div>
                </div>

                {editingId === app.id ? (
                  <select
                    autoFocus
                    defaultValue={app.status}
                    onChange={e => updateStatus(app.id, e.target.value)}
                    onBlur={() => setEditingId(null)}
                    className="bg-gray-800 border border-gray-700 rounded px-2 py-1 text-xs"
                  >
                    {ALL_STATUSES.map(s => (
                      <option key={s} value={s}>{STATUS_CONFIG[s]?.label}</option>
                    ))}
                  </select>
                ) : (
                  <button
                    onClick={() => setEditingId(app.id)}
                    className={`text-xs px-2 py-1 rounded font-medium ${statusCfg.color}`}
                  >
                    {statusCfg.label}
                  </button>
                )}

                {app.apply_url && (
                  <a
                    href={app.apply_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="text-xs text-blue-400 hover:text-blue-300"
                  >
                    View →
                  </a>
                )}
              </div>
            </div>
          )
        })}
      </div>
    </div>
  )
}
