import { useState, useEffect } from 'react'
import Dashboard from './pages/Dashboard'
import Jobs from './pages/Jobs'
import Applications from './pages/Applications'
import Analytics from './pages/Analytics'
import Setup from './pages/Setup'
import Sidebar from './components/Sidebar'

export default function App() {
  const [page, setPage] = useState('dashboard')
  const [candidateId, setCandidateId] = useState(() => {
    return parseInt(localStorage.getItem('candidateId') || '0')
  })

  useEffect(() => {
    if (candidateId) localStorage.setItem('candidateId', candidateId)
  }, [candidateId])

  if (!candidateId) {
    return <Setup onSetup={setCandidateId} />
  }

  const pages = { dashboard: Dashboard, jobs: Jobs, applications: Applications, analytics: Analytics }
  const PageComponent = pages[page] || Dashboard

  return (
    <div className="flex h-screen bg-gray-950 text-gray-100 overflow-hidden">
      <Sidebar currentPage={page} onNavigate={setPage} candidateId={candidateId} />
      <main className="flex-1 overflow-auto p-6">
        <PageComponent candidateId={candidateId} />
      </main>
    </div>
  )
}
