import { BrowserRouter, Link, Navigate, Outlet, Route, Routes } from 'react-router'
import { AuthProvider, useAuth } from '../features/auth'
import { WorkspaceLayout } from '../layouts/workspace'
import { AuthPage } from '../pages/auth'
import { Overview } from '../pages/overview'
import { History } from '../pages/history'
import { InvitePage } from '../pages/invite'
import { ReportPage } from '../pages/report'
import { CandidatePage } from '../pages/candidate'
import { Empty } from '../components/ui'
import { JobDetailPage, JobEditPage, JobEditor, JobInvitePage, JobsPage } from '../pages/jobs'
import { CandidateEditor, CandidateProfilePage, CandidatesPage } from '../pages/candidates'
import { ComparisonPage } from '../pages/comparison'

function Protected() {
  return useAuth().token ? <Outlet /> : <Navigate replace to="/login" />
}

export function App() {
  return <BrowserRouter basename="/app/"><Routes>
    <Route path="/candidate" element={<CandidatePage />} />
    <Route element={<AuthProvider><Outlet /></AuthProvider>}>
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
        <Route path="*" element={<Empty title="Page unavailable"><Link to="/">Return to overview</Link></Empty>} />
      </Route>
    </Route>
    </Route>
  </Routes></BrowserRouter>
}
