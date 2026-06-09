import { useState, useEffect } from 'react'
import { api } from '../api'

function StatCard({ label, value, color = 'blue', sub }) {
  const colors = {
    blue: 'text-blue-400 bg-blue-950',
    green: 'text-green-400 bg-green-950',
    yellow: 'text-yellow-400 bg-yellow-950',
    red: 'text-red-400 bg-red-950',
    purple: 'text-purple-400 bg-purple-950',
  }
  return (
    <div className={`rounded-lg p-4 border border-gray-800 ${colors[color]}`}>
      <div className="text-2xl font-bold font-mono">{value ?? '–'}</div>
      <div className="text-xs mt-1 opacity-80">{label}</div>
      {sub && <div className="text-xs opacity-60 mt-0.5">{sub}</div>}
    </div>
  )
}

export default function Dashboard({ candidateId }) {
  const [analytics, setAnalytics] = useState(null)
  const [sysStats, setSysStats] = useState(null)
  const [loading, setLoading] = useState(true)
  const [searching, setSearching] = useState(false)
  const [searchQuery, setSearchQuery] = useState('Software Engineer')
  const [searchMsg, setSearchMsg] = useState('')

  useEffect(() => {
    Promise.all([
      api.getAnalytics(candidateId).catch(() => null),
      api.systemStats().catch(() => null),
    ]).then(([a, s]) => {
      setAnalytics(a)
      setSysStats(s)
      setLoading(false)
    })
  }, [candidateId])

  const handleSearch = async () => {
    setSearching(true)
    setSearchMsg('')
    try {
      const res = await api.searchJobs({ query: searchQuery, location: '', max_jobs: 50 })
      setSearchMsg(`✓ ${res.message}`)
      const [scored] = await Promise.all([
        api.scoreJobs({ candidate_id: candidateId, min_score: 0 }),
      ])
      setSearchMsg(`✓ Collected & scored ${scored?.scored ?? '?'} jobs`)
      const a = await api.getAnalytics(candidateId)
      setAnalytics(a)
    } catch (e) {
      setSearchMsg(`Error: ${e.message}`)
    } finally {
      setSearching(false)
    }
  }

  const summary = analytics?.summary || {}
  const funnel = analytics?.funnel || {}

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h2 className="text-xl font-semibold text-gray-100">Dashboard</h2>
        <div className="flex gap-2">
          <input
            className="bg-gray-800 border border-gray-700 rounded px-3 py-1.5 text-sm text-gray-200 w-48"
            value={searchQuery}
            onChange={e => setSearchQuery(e.target.value)}
            placeholder="Job title to search..."
          />
          <button
            onClick={handleSearch}
            disabled={searching}
            className="bg-blue-600 hover:bg-blue-500 disabled:opacity-50 text-white px-4 py-1.5 rounded text-sm font-medium"
          >
            {searching ? 'Searching…' : 'Search & Score'}
          </button>
        </div>
      </div>

      {searchMsg && (
        <div className="bg-gray-800 border border-gray-700 rounded px-4 py-2 text-sm text-green-400">
          {searchMsg}
        </div>
      )}

      {loading ? (
        <div className="text-gray-500 text-sm">Loading analytics…</div>
      ) : (
        <>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
            <StatCard label="Applications Sent" value={summary.applied} color="blue" />
            <StatCard label="Interviews" value={summary.interviews} color="green" />
            <StatCard label="Offers" value={summary.offers} color="purple" />
            <StatCard label="Rejections" value={summary.rejections} color="red" />
          </div>

          <div className="grid grid-cols-3 gap-3">
            <StatCard
              label="Response Rate"
              value={`${summary.response_rate ?? 0}%`}
              color="yellow"
              sub="of sent applications"
            />
            <StatCard
              label="Interview Rate"
              value={`${summary.interview_rate ?? 0}%`}
              color="green"
            />
            <StatCard
              label="Avg Match Score"
              value={`${summary.avg_match_score ?? 0}%`}
              color="blue"
            />
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div className="bg-gray-900 border border-gray-800 rounded-lg p-4">
              <h3 className="text-sm font-semibold text-gray-300 mb-3">Application Funnel</h3>
              {[
                ['Applied', funnel.applied, 'bg-blue-500'],
                ['Viewed', funnel.viewed, 'bg-cyan-500'],
                ['Assessment', funnel.assessment, 'bg-yellow-500'],
                ['Interview', funnel.interview, 'bg-green-500'],
                ['Offer', funnel.offer, 'bg-purple-500'],
              ].map(([label, val, color]) => (
                <div key={label} className="flex items-center gap-3 mb-2">
                  <span className="text-xs text-gray-400 w-20">{label}</span>
                  <div className="flex-1 bg-gray-800 rounded-full h-2">
                    <div
                      className={`${color} h-2 rounded-full`}
                      style={{ width: `${Math.min(100, ((val || 0) / Math.max(funnel.applied || 1, 1)) * 100)}%` }}
                    />
                  </div>
                  <span className="text-xs font-mono text-gray-300 w-6 text-right">{val ?? 0}</span>
                </div>
              ))}
            </div>

            <div className="bg-gray-900 border border-gray-800 rounded-lg p-4">
              <h3 className="text-sm font-semibold text-gray-300 mb-3">Top Skills by Success</h3>
              {(analytics?.top_performing_skills || []).slice(0, 6).map(s => (
                <div key={s.skill} className="flex items-center gap-3 mb-2">
                  <span className="text-xs text-gray-400 w-28 truncate">{s.skill}</span>
                  <div className="flex-1 bg-gray-800 rounded-full h-2">
                    <div
                      className="bg-green-500 h-2 rounded-full"
                      style={{ width: `${s.success_rate}%` }}
                    />
                  </div>
                  <span className="text-xs font-mono text-gray-300 w-10 text-right">{s.success_rate}%</span>
                </div>
              ))}
              {!(analytics?.top_performing_skills?.length) && (
                <p className="text-xs text-gray-600">Apply to more jobs to see skill analytics</p>
              )}
            </div>
          </div>

          {sysStats && (
            <div className="grid grid-cols-4 gap-3">
              <StatCard label="Jobs Indexed" value={sysStats.total_jobs?.toLocaleString()} color="blue" />
              <StatCard label="Jobs Scored" value={sysStats.scored_jobs?.toLocaleString()} color="green" />
              <StatCard label="Total Applications" value={sysStats.total_applications?.toLocaleString()} color="yellow" />
              <StatCard label="Candidates" value={sysStats.total_candidates?.toLocaleString()} color="purple" />
            </div>
          )}
        </>
      )}
    </div>
  )
}
