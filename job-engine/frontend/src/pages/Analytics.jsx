import { useState, useEffect } from 'react'
import { api } from '../api'

export default function Analytics({ candidateId }) {
  const [analytics, setAnalytics] = useState(null)
  const [report, setReport] = useState('')
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    Promise.all([
      api.getAnalytics(candidateId).catch(() => null),
      api.getReport(candidateId).then(r => r.report).catch(() => ''),
    ]).then(([a, r]) => {
      setAnalytics(a)
      setReport(r)
      setLoading(false)
    })
  }, [candidateId])

  if (loading) return <div className="text-gray-500 text-sm">Loading analytics…</div>

  const summary = analytics?.summary || {}
  const byStatus = analytics?.apps_by_status || {}
  const bySource = analytics?.apps_by_source || {}
  const byCompany = analytics?.apps_by_company || {}
  const byRole = analytics?.apps_by_role || {}
  const byDay = analytics?.apps_by_day || {}
  const topSkills = analytics?.top_performing_skills || []

  return (
    <div className="space-y-6">
      <h2 className="text-lg font-semibold">Analytics</h2>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        {[
          ['Total Applications', summary.total_applications],
          ['Response Rate', `${summary.response_rate ?? 0}%`],
          ['Interview Rate', `${summary.interview_rate ?? 0}%`],
          ['Offer Rate', `${summary.offer_rate ?? 0}%`],
        ].map(([label, val]) => (
          <div key={label} className="bg-gray-900 border border-gray-800 rounded-lg p-3 text-center">
            <div className="text-xl font-bold font-mono text-blue-400">{val ?? 0}</div>
            <div className="text-xs text-gray-400 mt-1">{label}</div>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-2 gap-4">
        <TableSection title="Applications by Status" data={byStatus} />
        <TableSection title="Applications by Source" data={bySource} />
        <TableSection title="Top Companies" data={byCompany} limit={8} />
        <TableSection title="Top Roles" data={byRole} limit={8} />
      </div>

      {Object.keys(byDay).length > 0 && (
        <div className="bg-gray-900 border border-gray-800 rounded-lg p-4">
          <h3 className="text-sm font-semibold text-gray-300 mb-3">Applications Over Time</h3>
          <MiniChart data={byDay} />
        </div>
      )}

      {topSkills.length > 0 && (
        <div className="bg-gray-900 border border-gray-800 rounded-lg p-4">
          <h3 className="text-sm font-semibold text-gray-300 mb-3">Skill Success Rates (Bayesian)</h3>
          <div className="space-y-2">
            {topSkills.map(s => (
              <div key={s.skill} className="flex items-center gap-3">
                <span className="text-xs text-gray-400 w-32 truncate">{s.skill}</span>
                <div className="flex-1 bg-gray-800 rounded-full h-2">
                  <div
                    className="bg-green-500 h-2 rounded-full"
                    style={{ width: `${s.success_rate}%` }}
                  />
                </div>
                <span className="text-xs font-mono text-gray-300 w-12 text-right">{s.success_rate}%</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {report && (
        <div className="bg-gray-900 border border-gray-800 rounded-lg p-4">
          <h3 className="text-sm font-semibold text-gray-300 mb-3">Detailed Report</h3>
          <pre className="text-xs text-gray-400 whitespace-pre-wrap font-mono leading-5">{report}</pre>
        </div>
      )}
    </div>
  )
}

function TableSection({ title, data, limit = 10 }) {
  const entries = Object.entries(data).slice(0, limit)
  const maxVal = Math.max(...entries.map(([, v]) => v), 1)

  return (
    <div className="bg-gray-900 border border-gray-800 rounded-lg p-4">
      <h3 className="text-sm font-semibold text-gray-300 mb-3">{title}</h3>
      {entries.length === 0 ? (
        <p className="text-xs text-gray-600">No data yet</p>
      ) : (
        <div className="space-y-2">
          {entries.map(([key, val]) => (
            <div key={key} className="flex items-center gap-2">
              <span className="text-xs text-gray-400 w-28 truncate capitalize">{key}</span>
              <div className="flex-1 bg-gray-800 rounded-full h-1.5">
                <div
                  className="bg-blue-500 h-1.5 rounded-full"
                  style={{ width: `${(val / maxVal) * 100}%` }}
                />
              </div>
              <span className="text-xs font-mono text-gray-300 w-6 text-right">{val}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

function MiniChart({ data }) {
  const entries = Object.entries(data).sort(([a], [b]) => a.localeCompare(b))
  const maxVal = Math.max(...entries.map(([, v]) => v), 1)

  return (
    <div className="flex items-end gap-1 h-24">
      {entries.map(([day, val]) => (
        <div key={day} className="flex-1 flex flex-col items-center gap-1">
          <div
            className="w-full bg-blue-500 rounded-t"
            style={{ height: `${(val / maxVal) * 80}px` }}
            title={`${day}: ${val}`}
          />
          <span className="text-gray-600 font-mono" style={{ fontSize: '8px' }}>
            {day.slice(5)}
          </span>
        </div>
      ))}
    </div>
  )
}
