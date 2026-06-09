const BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000/api/v1'

async function req(path, options = {}) {
  const res = await fetch(`${BASE}${path}`, {
    headers: { 'Content-Type': 'application/json', ...options.headers },
    ...options,
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }))
    throw new Error(err.detail || 'Request failed')
  }
  return res.json()
}

export const api = {
  // Candidate
  getCandidate: (id) => req(`/candidates/${id}`),
  updatePreferences: (id, data) => req(`/candidates/${id}/preferences`, { method: 'PUT', body: JSON.stringify(data) }),
  parseResume: (file) => {
    const form = new FormData()
    form.append('file', file)
    return fetch(`${BASE}/candidates/parse-resume`, { method: 'POST', body: form }).then(r => r.json())
  },

  // Jobs
  searchJobs: (data) => req('/jobs/search', { method: 'POST', body: JSON.stringify(data) }),
  scoreJobs: (data) => req('/jobs/score', { method: 'POST', body: JSON.stringify(data) }),
  listJobs: (params = {}) => {
    const qs = new URLSearchParams(params).toString()
    return req(`/jobs?${qs}`)
  },
  getJob: (id) => req(`/jobs/${id}`),
  generateDocuments: (jobId, candidateId) => req(`/applications/generate-documents/${jobId}?candidate_id=${candidateId}`, { method: 'POST' }),

  // Applications
  listApplications: (candidateId) => req(`/applications?candidate_id=${candidateId}`),
  updateApplicationStatus: (id, data) => req(`/applications/${id}/status`, { method: 'PUT', body: JSON.stringify(data) }),

  // Analytics
  getAnalytics: (candidateId) => req(`/analytics/${candidateId}`),
  getReport: (candidateId) => req(`/analytics/${candidateId}/report`),

  // Email
  checkEmails: (candidateId, sinceDays = 7) => req(`/email/check?candidate_id=${candidateId}&since_days=${sinceDays}`, { method: 'POST' }),

  // System
  health: () => req('/health'),
  systemStats: () => req('/system/stats'),
}
