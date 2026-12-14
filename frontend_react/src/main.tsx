import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { App, preloadInitialRoute } from './app/app'
import { RouteLoading } from './components/route-state'
import './styles.css'

const client = new QueryClient({
  defaultOptions: { queries: { retry: false, staleTime: 20_000 }, mutations: { retry: false } },
})

const root = createRoot(document.getElementById('root')!)
root.render(<RouteLoading />)

let hasRecruiterSession = false
try { hasRecruiterSession = Boolean(sessionStorage.getItem('hirepilot.recruiter.session')) } catch { /* Memory-only mode. */ }

void preloadInitialRoute(window.location.pathname, hasRecruiterSession).then(() => {
  root.render(<StrictMode><QueryClientProvider client={client}><App /></QueryClientProvider></StrictMode>)
})
