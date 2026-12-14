import { ArrowUpRight, BriefcaseBusiness, ClipboardList, LayoutDashboard, LogOut, Plus, Users } from 'lucide-react'
import { Link, NavLink, Outlet, useLocation } from 'react-router'
import { Suspense, useEffect, useRef } from 'react'
import { useAuth } from '../features/auth'
import { Brand } from '../components/brand'
import { RouteLoading } from '../components/route-state'

export function WorkspaceLayout() {
  const { signOut } = useAuth()
  const { pathname } = useLocation()
  const main = useRef<HTMLElement>(null)
  useEffect(() => { main.current?.focus() }, [pathname])
  const section = pathname === '/' ? 'Overview' : pathname.startsWith('/jobs') ? 'Jobs' : pathname.startsWith('/candidates') ? 'Candidates' : pathname.endsWith('/new') ? 'New invitation'
    : pathname.split('/').filter(Boolean).length > 1 ? 'Assessment report' : 'Interviews'
  return <div className="workspace">
    <a className="skip-link" href="#main-content">Skip to main content</a>
    <aside className="sidebar">
      <div className="sidebar-top"><Link className="brand-link" to="/" aria-label="HirePilot overview"><Brand /></Link>
        <div className="workspace-name">Recruiter workspace</div></div>
      <nav className="navigation" aria-label="Workspace">
        <NavLink end to="/"><LayoutDashboard size={17} aria-hidden="true" /> Overview</NavLink>
        <NavLink to="/jobs" onPointerEnter={() => void import('../pages/jobs').catch(() => undefined)}
          onFocus={() => void import('../pages/jobs').catch(() => undefined)}><BriefcaseBusiness size={17} aria-hidden="true" /> Jobs</NavLink>
        <NavLink to="/candidates"><Users size={17} aria-hidden="true" /> Candidates</NavLink>
        <NavLink end={pathname.endsWith('/new')} to="/interviews"><ClipboardList size={17} aria-hidden="true" /> Interviews</NavLink>
        <NavLink to="/interviews/new"><Plus size={17} aria-hidden="true" /> New invitation</NavLink>
      </nav>
      <div className="sidebar-bottom">
        <a href="/recruiter.html">Legacy workspace <ArrowUpRight size={14} aria-hidden="true" /></a>
        <button type="button" onClick={signOut}><LogOut size={16} aria-hidden="true" /> Sign out</button>
      </div>
    </aside>
    <div className="workspace-body">
      <header className="topbar"><span>Recruiter workspace</span><span className="breadcrumb" aria-current="page">{section}</span></header>
      <main id="main-content" tabIndex={-1} ref={main}><Suspense fallback={<RouteLoading />}><Outlet /></Suspense></main>
    </div>
  </div>
}
