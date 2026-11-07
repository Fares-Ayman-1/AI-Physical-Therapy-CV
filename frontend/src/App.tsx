// Phase 2 placeholder: proves the frontend, the API and the database are connected.
// The real pages are built in Phase 5.
import { useQuery } from '@tanstack/react-query'

import { apiGet } from './api/client'
import './App.css'

type Health = { status: string; database: string }

export default function App() {
  const health = useQuery({ queryKey: ['health'], queryFn: () => apiGet<Health>('/health'), retry: false })

  const state = health.isPending ? 'checking' : health.isError ? 'down' : health.data.status === 'ok' ? 'up' : 'down'
  const label = { checking: 'Checking…', up: 'Connected', down: 'Not reachable' }[state]

  return (
    <main className="setup">
      <header className="setup__brand">
        <img src="/favicon.svg" alt="" width={40} height={40} />
        <span>AI Physical Therapy</span>
      </header>
      <section className="setup__card" aria-live="polite">
        <h1>Project setup</h1>
        <p className="setup__muted">The pages are built in the next phases. This screen checks the connections.</p>
        <dl>
          <div>
            <dt>Frontend</dt>
            <dd className="chip chip--up">Running</dd>
          </div>
          <div>
            <dt>API and database</dt>
            <dd className={`chip chip--${state}`}>{label}</dd>
          </div>
        </dl>
      </section>
    </main>
  )
}
