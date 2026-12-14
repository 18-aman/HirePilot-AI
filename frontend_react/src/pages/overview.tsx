import { ArrowUpRight, CalendarDays, CheckCircle2, Clock3, Layers, Plus, Timer } from 'lucide-react'
import { Link } from 'react-router'
import { recentFirst, statusLabel, summarize, useSessions } from '../features/sessions'
import { SessionTable } from '../components/session-table'
import { Empty, Failure, Loading, PageTitle } from '../components/ui'
import { RecruitmentAnalytics } from './analytics'

export function Overview() {
  const query = useSessions()
  const data = query.data
  const totals = data && summarize(data)
  const stats = [
    { label: 'Total sessions', value: totals?.total, icon: Layers },
    { label: 'Pending', value: totals?.pending, icon: Clock3 },
    { label: 'In progress', value: totals?.active, icon: Timer },
    { label: 'Completed', value: totals?.completed, icon: CheckCircle2 },
  ]
  return <>
    <PageTitle eyebrow="Recruitment" title="Interview overview"
      description="Track technical interview sessions and review candidate assessments."
      action={<Link className="button primary" to="/interviews/new"><Plus size={17} aria-hidden="true" /> New invitation</Link>} />
    <section aria-label="Interview session counts" className="stat-grid">
      {stats.map(({ label, value, icon: Icon }) => <div className="panel stat" key={label}>
        <div className="stat-header"><span>{label}</span><span className="stat-icon"><Icon size={17} aria-hidden="true" /></span></div>
        <strong>{value ?? (query.isPending ? 'Loading' : 'Unavailable')}</strong>
      </div>)}
    </section>
    {totals && (totals.incomplete > 0 || totals.other.length > 0) && <div className="other-counts" aria-label="Other session statuses">
      {totals.incomplete > 0 && <span>Incomplete <strong>{totals.incomplete}</strong></span>}
      {totals.other.map(([status, count]) => <span key={status}>{statusLabel(status)} <strong>{count}</strong></span>)}
    </div>}
    <section className="panel data-panel" aria-labelledby="recent-title">
      <div className="panel-heading">
        <div className="heading-icon"><CalendarDays size={19} aria-hidden="true" /></div>
        <div><h2 id="recent-title">Recent sessions</h2><p>Most recently created interviews.</p></div>
        <Link to="/interviews" className="button secondary compact">View history <ArrowUpRight size={14} aria-hidden="true" /></Link>
      </div>
      {query.isPending && <Loading>Loading interview sessions...</Loading>}
      {query.isError && <Failure title="Could not load sessions" retry={() => void query.refetch()}>{query.error.message}</Failure>}
      {!query.isError && data && (data.length ? <SessionTable rows={recentFirst(data).slice(0, 6)} />
        : <Empty title="No interviews yet">Create an invitation to start a technical interview.</Empty>)}
    </section>
    <RecruitmentAnalytics />
  </>
}
