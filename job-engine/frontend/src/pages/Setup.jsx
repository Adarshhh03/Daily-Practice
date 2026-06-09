import { useState } from 'react'
import { api } from '../api'

export default function Setup({ onSetup }) {
  const [step, setStep] = useState('upload')
  const [file, setFile] = useState(null)
  const [parsing, setParsing] = useState(false)
  const [parsed, setParsed] = useState(null)
  const [prefs, setPrefs] = useState({
    salary_min: 80000,
    salary_max: 150000,
    currency: 'USD',
    notice_period_days: 30,
    work_authorization: 'Authorized',
    remote_preference: 'hybrid',
    willing_to_relocate: false,
    preferred_locations: [],
    location: '',
  })
  const [error, setError] = useState('')

  const handleUpload = async () => {
    if (!file) return
    setParsing(true)
    setError('')
    try {
      const result = await api.parseResume(file)
      if (result.error || result.detail) throw new Error(result.error || result.detail)
      setParsed(result)
      setStep('preferences')
    } catch (e) {
      setError(e.message)
    } finally {
      setParsing(false)
    }
  }

  const handleSavePrefs = async () => {
    try {
      await api.updatePreferences(parsed.candidate_id, prefs)
      onSetup(parsed.candidate_id)
    } catch (e) {
      setError(e.message)
    }
  }

  if (step === 'upload') {
    return (
      <div className="flex items-center justify-center h-screen bg-gray-950">
        <div className="bg-gray-900 border border-gray-800 rounded-xl p-8 w-full max-w-md">
          <h1 className="text-2xl font-bold text-blue-400 mb-2">Job Engine</h1>
          <p className="text-gray-400 text-sm mb-6">Autonomous · Open Source · Zero Paid APIs</p>

          <div className="space-y-4">
            <div>
              <label className="text-sm text-gray-300 block mb-2">Upload Your Resume</label>
              <div
                className="border-2 border-dashed border-gray-700 rounded-lg p-8 text-center cursor-pointer hover:border-blue-600 transition-colors"
                onClick={() => document.getElementById('resume-input').click()}
                onDragOver={e => e.preventDefault()}
                onDrop={e => { e.preventDefault(); setFile(e.dataTransfer.files[0]) }}
              >
                {file ? (
                  <div className="text-green-400 text-sm">{file.name}</div>
                ) : (
                  <div className="text-gray-500 text-sm">
                    <div className="text-2xl mb-2">📄</div>
                    <div>Drop your resume here or click to browse</div>
                    <div className="text-xs mt-1 text-gray-600">PDF, TXT, or DOCX</div>
                  </div>
                )}
              </div>
              <input
                id="resume-input"
                type="file"
                accept=".pdf,.txt,.docx"
                className="hidden"
                onChange={e => setFile(e.target.files[0])}
              />
            </div>

            {error && <div className="text-red-400 text-sm bg-red-950 border border-red-900 rounded p-2">{error}</div>}

            <button
              onClick={handleUpload}
              disabled={!file || parsing}
              className="w-full bg-blue-600 hover:bg-blue-500 disabled:opacity-50 text-white py-2.5 rounded-lg font-medium"
            >
              {parsing ? 'Parsing Resume…' : 'Parse Resume & Continue'}
            </button>
          </div>
        </div>
      </div>
    )
  }

  return (
    <div className="flex items-center justify-center min-h-screen bg-gray-950 py-8">
      <div className="bg-gray-900 border border-gray-800 rounded-xl p-8 w-full max-w-lg">
        <h2 className="text-xl font-bold text-gray-100 mb-1">Resume Parsed Successfully</h2>
        <p className="text-green-400 text-sm mb-6">
          Found {parsed?.skills_found} skills · {parsed?.experience_entries} experiences · {parsed?.projects_found} projects
        </p>

        <h3 className="text-sm font-semibold text-gray-300 mb-3">Set Your Preferences</h3>

        <div className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="text-xs text-gray-400">Min Salary</label>
              <input
                type="number"
                value={prefs.salary_min}
                onChange={e => setPrefs(p => ({ ...p, salary_min: parseInt(e.target.value) }))}
                className="w-full mt-1 bg-gray-800 border border-gray-700 rounded px-2 py-1.5 text-sm"
              />
            </div>
            <div>
              <label className="text-xs text-gray-400">Max Salary</label>
              <input
                type="number"
                value={prefs.salary_max}
                onChange={e => setPrefs(p => ({ ...p, salary_max: parseInt(e.target.value) }))}
                className="w-full mt-1 bg-gray-800 border border-gray-700 rounded px-2 py-1.5 text-sm"
              />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="text-xs text-gray-400">Remote Preference</label>
              <select
                value={prefs.remote_preference}
                onChange={e => setPrefs(p => ({ ...p, remote_preference: e.target.value }))}
                className="w-full mt-1 bg-gray-800 border border-gray-700 rounded px-2 py-1.5 text-sm"
              >
                <option value="remote">Remote Only</option>
                <option value="hybrid">Hybrid</option>
                <option value="onsite">On-Site</option>
              </select>
            </div>
            <div>
              <label className="text-xs text-gray-400">Notice Period (days)</label>
              <input
                type="number"
                value={prefs.notice_period_days}
                onChange={e => setPrefs(p => ({ ...p, notice_period_days: parseInt(e.target.value) }))}
                className="w-full mt-1 bg-gray-800 border border-gray-700 rounded px-2 py-1.5 text-sm"
              />
            </div>
          </div>

          <div>
            <label className="text-xs text-gray-400">Current Location</label>
            <input
              type="text"
              value={prefs.location}
              onChange={e => setPrefs(p => ({ ...p, location: e.target.value }))}
              placeholder="e.g. San Francisco, CA"
              className="w-full mt-1 bg-gray-800 border border-gray-700 rounded px-2 py-1.5 text-sm"
            />
          </div>

          <div>
            <label className="text-xs text-gray-400">Work Authorization</label>
            <input
              type="text"
              value={prefs.work_authorization}
              onChange={e => setPrefs(p => ({ ...p, work_authorization: e.target.value }))}
              placeholder="e.g. US Citizen, H1B, etc."
              className="w-full mt-1 bg-gray-800 border border-gray-700 rounded px-2 py-1.5 text-sm"
            />
          </div>

          <div className="flex items-center gap-2">
            <input
              type="checkbox"
              id="relocate"
              checked={prefs.willing_to_relocate}
              onChange={e => setPrefs(p => ({ ...p, willing_to_relocate: e.target.checked }))}
              className="rounded"
            />
            <label htmlFor="relocate" className="text-sm text-gray-300">Willing to relocate</label>
          </div>
        </div>

        {error && <div className="text-red-400 text-sm mt-3 bg-red-950 border border-red-900 rounded p-2">{error}</div>}

        <button
          onClick={handleSavePrefs}
          className="w-full mt-5 bg-blue-600 hover:bg-blue-500 text-white py-2.5 rounded-lg font-medium"
        >
          Save & Launch Dashboard →
        </button>
      </div>
    </div>
  )
}
