import { Suspense, createElement, lazy } from 'react'
import type { ComponentType } from 'react'
import { BrowserRouter, Link, Route, Routes } from 'react-router'
import { RouteErrorBoundary, RouteLoading } from '../components/route-state'

function route<Props extends object>(load: () => Promise<ComponentType<Props>>) {
  let pending: ReturnType<typeof load> | undefined
  let loaded: ComponentType<Props> | undefined
  const preload = () => pending ??= load().then(component => { loaded = component; return component })
  const Deferred = lazy(async () => ({ default: await preload() }))
  return Object.assign(function RouteComponent(props: Props) {
    const Screen: ComponentType<Props> = loaded ?? Deferred
    return createElement(Screen, props)
  }, { preload })
}

const RecruiterRoutes = route(() => import('./recruiter-routes').then(module => module.RecruiterRoutes))
const Protected = route(() => import('./recruiter-routes').then(module => module.Protected))
const WorkspaceLayout = route(() => import('./recruiter-routes').then(module => module.WorkspaceLayout))
const AuthPage = route(() => import('../pages/auth').then(module => module.AuthPage))
const Overview = route(() => import('../pages/overview').then(module => module.Overview))
const History = route(() => import('../pages/history').then(module => module.History))
const InvitePage = route(() => import('../pages/invite').then(module => module.InvitePage))
const ReportPage = route(() => import('../pages/report').then(module => module.ReportPage))
const CandidatePage = route(() => import('../pages/candidate').then(module => module.CandidatePage))
const JobsPage = route(() => import('../pages/jobs').then(module => module.JobsPage))
const JobDetailPage = route(() => import('../pages/jobs').then(module => module.JobDetailPage))
const JobEditor = route(() => import('../pages/jobs').then(module => module.JobEditor))
const JobEditPage = route(() => import('../pages/jobs').then(module => module.JobEditPage))
const JobInvitePage = route(() => import('../pages/jobs').then(module => module.JobInvitePage))
const CandidatesPage = route(() => import('../pages/candidates').then(module => module.CandidatesPage))
const CandidateEditor = route(() => import('../pages/candidates').then(module => module.CandidateEditor))
const CandidateProfilePage = route(() => import('../pages/candidates').then(module => module.CandidateProfilePage))
const ComparisonPage = route(() => import('../pages/comparison').then(module => module.ComparisonPage))

// Start the matched leaf while its parent layout loads. React still owns the fallback and error state.
export function preloadInitialRoute(pathname: string, hasRecruiterSession: boolean) {
  const path = pathname.replace(/^\/app\/?/, '')
  const segments = path.split('/').filter(Boolean)
  const [section, id, action] = segments
  if (section === 'candidate') {
    return Promise.allSettled([CandidatePage.preload()])
  }
  if (!hasRecruiterSession || section === 'login' || section === 'register') {
    return Promise.allSettled([RecruiterRoutes.preload(), Protected.preload(), AuthPage.preload()])
  }
  let leaf: { preload: () => Promise<unknown> } = Overview
  if (section === 'jobs') {
    leaf = !id ? JobsPage : id === 'new' ? JobEditor : action === 'invite' ? JobInvitePage : action === 'compare' ? ComparisonPage : action === 'edit' ? JobEditPage : JobDetailPage
  } else if (section === 'candidates') {
    leaf = !id ? CandidatesPage : id === 'new' ? CandidateEditor : CandidateProfilePage
  } else if (section === 'interviews') {
    leaf = !id ? History : id === 'new' ? InvitePage : ReportPage
  }
  return Promise.allSettled([RecruiterRoutes.preload(), Protected.preload(), WorkspaceLayout.preload(), leaf.preload()])
}

export function App() {
  return <BrowserRouter basename="/app/"><RouteErrorBoundary><Suspense fallback={<RouteLoading />}><Routes>
    <Route path="/candidate" element={<CandidatePage />} />
    <Route element={<RecruiterRoutes />}>
    <Route path="/login" element={<AuthPage key="login" mode="login" />} />
    <Route path="/register" element={<AuthPage key="register" mode="register" />} />
    <Route element={<Protected />}>
      <Route element={<WorkspaceLayout />}>
        <Route index element={<Overview />} />
        <Route path="interviews" element={<History />} />
        <Route path="interviews/new" element={<InvitePage />} />
        <Route path="interviews/:reference" element={<ReportPage />} />
        <Route path="jobs" element={<JobsPage />} />
        <Route path="jobs/new" element={<JobEditor />} />
        <Route path="jobs/:id" element={<JobDetailPage />} />
        <Route path="jobs/:id/edit" element={<JobEditPage />} />
        <Route path="jobs/:id/invite" element={<JobInvitePage />} />
        <Route path="jobs/:id/compare" element={<ComparisonPage />} />
        <Route path="candidates" element={<CandidatesPage />} />
        <Route path="candidates/new" element={<CandidateEditor />} />
        <Route path="candidates/:id" element={<CandidateProfilePage />} />
        <Route path="candidates/:id/edit" element={<CandidateProfilePage edit />} />
        <Route path="*" element={<section className="panel state"><h1>Page unavailable</h1><Link to="/">Return to overview</Link></section>} />
      </Route>
    </Route>
    </Route>
  </Routes></Suspense></RouteErrorBoundary></BrowserRouter>
}
