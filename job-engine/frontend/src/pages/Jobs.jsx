import { useState, useEffect, useCallback } from 'react'
import { api } from '../api'

const STATUS_COLORS = {
  new: 'text-gray-400',
  scored: 'text-blue-400',
  applied: 'text-green-400',
  skipped: 'text-gray-600',
}

export default function Jobs({ candidateId }) {
  const [jobs, setJobs] = useState([])
  const [total, setTotal] = useState(0)
  const [loading, setLoading] = useState(true)
  const [selected, setSelected] = useState(null)
  const [filters, setFilters] = useState({ min_score: 0, status: '', limit: 30, offset: 0 })
  const [genStatus, setGenStatus] = useState({})

  const loadJobs = useCallback(() => {
    setLoading(true)
    const params = { ...filters }
    if (!params.status) delete params.status
    api.listJobs(params)
      .then(r => { setJobs(r.jobs || []); setTotal(r.total || 0) })
      .catch(console.error)
      .finally(() => setLoading(false))
  }, [filters])

  useEffect(() => { loadJobs() }, [loadJobs])

  const generateDocs = async (jobId) => {
    setGenStatus(s => ({ ...s, [jobId]: 'generating' }))
    try {
      const res = await api.generateDocuments(jobId, candidateId)
      setGenStatus(s => ({ ...s, [jobId]: 'done' }))
      alert(`Documents generated!\nResume: ${res.resume_path}\nCover Letter: ${res.cover_letter_path}`)
    } catch (e) {
      setGenStatus(s => ({ ...s, [jobId]: 'error' }))
      alert(`Error: ${e.message}`)
    }
  }

  return (
    <div className="flex gap-4 h-full">
      <div className="w-80 flex-shrink-0 space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-semibold">Jobs ({total})</h2>
          <button
            onClick={loadJobs}
            className="text-xs text-blue-400 hover:text-blue-300"
          >
            Refresh
          </button>
        </div>

        <div className="bg-gray-900 border border-gray-800 rounded-lg p-3 space-y-2">
          <div>
            <label className="text-xs text-gray-400">Min Score (%)</label>
            <input
              type="number"
              min={0} max={100}
              value={Math.round(filters.min_score * 100)}
              onChange={e => setFilters(f => ({ ...f, min_score: parseInt(e.target.value) / 100, offset: 0 }))}
              className="w-full mt-1 bg-gray-800 border border-gray-700 rounded px-2 py-1 text-sm"
            />
          </div>
          <div>
            <label className="text-xs text-gray-400">Status</label>
            <select
              value={filters.status}
              onChange={e => setFilters(f => ({ ...f, status: e.target.value, offset: 0 }))}
              className="w-full mt-1 bg-gray-800 border border-gray-700 rounded px-2 py-1 text-sm"
            >
              <option value="">All</option>
              <option value="new">New</option>
              <option value="scored">Scored</option>
              <option value="applied">Applied</option>
            </select>
          </div>
        </div>

        <div className="space-y-2 overflow-y-auto" style={{ maxHeight: 'calc(100vh - 280px)' }}>
          {loading && <div className="text-gray-500 text-sm">Loading…</div>}
          {!loading && jobs.length === 0 && (
            <div className="text-gray-500 text-sm">No jobs found. Run a search from the Dashboard.</div>
          )}
          {jobs.map(job => (
            <button
              key={job.id}
              onClick={() => setSelected(job)}
              className={`w-full text-left bg-gray-900 border rounded-lg p-3 hover:border-blue-700 transition-colors ${
                selected?.id === job.id ? 'border-blue-600' : 'border-gray-800'
              }`}
            >
              <div className="flex items-start justify-between gap-2">
                <div className="min-w-0">
                  <div className="text-sm font-medium text-gray-100 truncate">{job.title}</div>
                  <div className="text-xs text-gray-400 mt-0.5 truncate">{job.company}</div>
                  <div className="text-xs text-gray-500 mt-0.5 flex items-center gap-2">
                    <span>{job.location || 'Unknown'}</span>
                    {job.is_remote && <span className="text-green-500">Remote</span>}
                  </div>
                </div>
                <div className="flex-shrink-0 text-right">
                  <div className="text-sm font-bold font-mono text-blue-400">{job.match_score}%</div>
                  <div className={`text-xs ${STATUS_COLORS[job.status] || 'text-gray-500'}`}>{job.status}</div>
                </div>
              </div>
            </button>
          ))}
        </div>

        {total > filters.limit && (
          <div className="flex gap-2">
            <button
              onClick={() => setFilters(f => ({ ...f, offset: Math.max(0, f.offset - f.limit) }))}
              disabled={filters.offset === 0}
              className="flex-1 bg-gray-800 hover:bg-gray-700 disabled:opacity-40 text-sm py-1 rounded"
            >
              Prev
            </button>
            <button
              onClick={() => setFilters(f => ({ ...f, offset: f.offset + f.limit }))}
              disabled={filters.offset + filters.limit >= total}
              className="flex-1 bg-gray-800 hover:bg-gray-700 disabled:opacity-40 text-sm py-1 rounded"
            >
              Next
            </button>
          </div>
        )}
      </div>

      <div className="flex-1 overflow-y-auto">
        {selected ? (
          <JobDetail
            job={selected}
            onGenerate={() => generateDocs(selected.id)}
            genStatus={genStatus[selected.id]}
          />
        ) : (
          <div className="flex items-center justify-center h-full text-gray-600">
            Select a job to view details
          </div>
        )}
      </div>
    </div>
  )
}

function JobDetail({ job, onGenerate, genStatus }) {
  const [detail, setDetail] = useState(null)

  useEffect(() => {
    api.getJob(job.id).then(setDetail).catch(console.error)
  }, [job.id])

  const d = detail || job
  return (
    <div className="bg-gray-900 border border-gray-800 rounded-lg p-5 space-y-4">
      <div className="flex items-start justify-between">
        <div>
          <h3 className="text-lg font-semibold text-gray-100">{d.title}</h3>
          <p className="text-blue-400 font-medium">{d.company}</p>
          <p className="text-sm text-gray-400 mt-1">
            {d.location} {d.is_remote && '· Remote'} {d.job_type && `· ${d.job_type}`}
          </p>
        </div>
        <div className="text-right">
          <div className="text-2xl font-bold font-mono text-blue-400">{d.match_score}%</div>
          <div className="text-xs text-gray-400">match</div>
          {d.salary_min && (
            <div className="text-xs text-green-400 mt-1">
              ${d.salary_min?.toLocaleString()} – ${d.salary_max?.toLocaleString()}
            </div>
          )}
        </div>
      </div>

      <div className="grid grid-cols-3 gap-3 text-center">
        {[
          ['Skill Score', d.skill_score],
          ['Experience', d.experience_score],
          ['Projects', d.project_score],
        ].map(([label, val]) => (
          <div key={label} className="bg-gray-800 rounded p-2">
            <div className="text-sm font-mono text-blue-300">{val ?? 0}%</div>
            <div className="text-xs text-gray-500">{label}</div>
          </div>
        ))}
      </div>

      {d.required_skills?.length > 0 && (
        <div>
          <h4 className="text-xs text-gray-400 uppercase tracking-wider mb-2">Required Skills</h4>
          <div className="flex flex-wrap gap-1.5">
            {d.required_skills.map(s => (
              <span key={s} className="bg-blue-950 text-blue-300 text-xs px-2 py-0.5 rounded">{s}</span>
            ))}
          </div>
        </div>
      )}

      {d.ats_keywords?.length > 0 && (
        <div>
          <h4 className="text-xs text-gray-400 uppercase tracking-wider mb-2">ATS Keywords</h4>
          <div className="flex flex-wrap gap-1.5">
            {d.ats_keywords.slice(0, 20).map(k => (
              <span key={k} className="bg-gray-800 text-gray-400 text-xs px-2 py-0.5 rounded border border-gray-700">{k}</span>
            ))}
          </div>
        </div>
      )}

      {d.description && (
        <div>
          <h4 className="text-xs text-gray-400 uppercase tracking-wider mb-2">Description</h4>
          <pre className="text-xs text-gray-400 whitespace-pre-wrap font-sans leading-5 max-h-48 overflow-y-auto">
            {d.description.slice(0, 1500)}{d.description.length > 1500 ? '…' : ''}
          </pre>
        </div>
      )}

      <div className="flex gap-2 pt-2">
        <button
          onClick={onGenerate}
          disabled={genStatus === 'generating'}
          className="bg-green-700 hover:bg-green-600 disabled:opacity-50 text-white px-4 py-2 rounded text-sm font-medium"
        >
          {genStatus === 'generating' ? 'Generating…' : genStatus === 'done' ? '✓ Generated' : 'Generate Resume + Cover Letter'}
        </button>
        {d.apply_url && (
          <a
            href={d.apply_url}
            target="_blank"
            rel="noopener noreferrer"
            className="bg-blue-700 hover:bg-blue-600 text-white px-4 py-2 rounded text-sm font-medium"
          >
            Apply Now →
          </a>
        )}
      </div>
    </div>
  )
}
