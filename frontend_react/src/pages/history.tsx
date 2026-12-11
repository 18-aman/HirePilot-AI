import { Plus, Search } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router'
import { SessionTable } from '../components/session-table'
import { Empty, Failure, Loading, PageTitle } from '../components/ui'
import { filterSessions, recentFirst, statusLabel, useSessions } from '../features/sessions'

export function History() {
  const query = useSessions()
  const [filter, setFilter] = useState('')
  const [status, setStatus] = useState('')
  const statuses = Array.from(new Set(query.data?.map((row) => row.status) ?? [])).sort()
  const rows = query.data && recentFirst(filterSessions(query.data, filter, status))
  return <>
    <PageTitle eyebrow="Recruitment" title="Interview history" description="Find interviews and open their assessment reports."
      action={<Link className="button primary" to="/interviews/new"><Plus size={17} aria-hidden="true" /> New invitation</Link>} />
    <section className="panel data-panel" aria-label="Interview history">
      <div className="filters">
        <div className="search"><Search size={17} aria-hidden="true" />
          <label htmlFor="session-search" className="sr-only">Search by candidate or role</label>
          <input id="session-search" type="search" placeholder="Search candidate or role" value={filter} onChange={(event) => setFilter(event.target.value)} />
        </div>
        <div className="status-filter"><label htmlFor="session-status" className="sr-only">Filter by status</label>
          <select id="session-status" value={status} onChange={(event) => setStatus(event.target.value)}>
            <option value="">All statuses</option>
            {statuses.map((item) => <option key={item} value={item}>{statusLabel(item)}</option>)}
          </select>
        </div>
        {rows && <span role="status" className="muted">{rows.length} {rows.length === 1 ? 'session' : 'sessions'}</span>}
      </div>
      {query.isPending && <Loading>Loading interview history...</Loading>}
      {query.isError && <Failure title="Could not load interview history" retry={() => void query.refetch()}>{query.error.message}</Failure>}
      {!query.isError && rows && (rows.length ? <SessionTable rows={rows} /> : <Empty title={filter || status ? 'No matching interviews' : 'No interviews yet'}>
        {filter || status ? <button className="button secondary compact" onClick={() => { setFilter(''); setStatus('') }}>Clear filters</button>
          : 'Created sessions will appear here.'}</Empty>)}
    </section>
  </>
}
