import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { Link } from 'react-router'
import { Empty, Failure, Loading } from '../components/ui'
import { distributionLabel } from '../features/analytics'
import { useAuth } from '../features/auth'
import { displayLabel } from '../features/jobs'
import { formatDate } from '../features/sessions'

function Pages({ offset, more, update }: { offset: number; more: boolean; update: (value: number) => void }) {
  return (offset > 0 || more) && <div className="job-actions"><button className="button secondary" disabled={!offset} onClick={() => update(offset - 20)}>Previous</button>
    <button className="button secondary" disabled={!more} onClick={() => update(offset + 20)}>Next</button></div>
}

function Distribution({ bins }: { bins: Record<string, number> }) {
  const total = Object.values(bins).reduce((sum, count) => sum + count, 0)
  if (!total) return <p>Compatible numeric scores are unavailable.</p>
  return <ul className="analytics-bars">{Object.entries(bins).sort().map(([bin, count]) => <li key={bin}>
    <span>{distributionLabel(bin)}</span><meter min={0} max={total} value={count} aria-label={`Scores ${distributionLabel(bin)}`} /><strong>{count}</strong>
  </li>)}</ul>
}

export function RecruitmentAnalytics() {
  const { api } = useAuth()
  const [filters, setFilters] = useState<Record<string, string>>({})
  const [search, setSearch] = useState('')
  const [jobOffset, setJobOffset] = useState(0)
  const [assessmentOffset, setAssessmentOffset] = useState(0)
  const jobs = useQuery({ queryKey: ['jobs', 'analytics-picker', search], queryFn: ({ signal }) =>
    api!.jobs(new URLSearchParams({ q: search, limit: '50' }), signal) })
  const dashboard = useQuery({ queryKey: ['analytics', filters, jobOffset], queryFn: ({ signal }) =>
    api!.analytics(new URLSearchParams({ ...filters, offset: String(jobOffset) }), signal) })
  const assessment = useQuery({ queryKey: ['analytics-assessments', filters, assessmentOffset], queryFn: ({ signal }) =>
    api!.assessments(new URLSearchParams({ ...filters, offset: String(assessmentOffset) }), signal) })
  const values = dashboard.data?.metrics
  return <section className="panel form-panel job-section" aria-label="Recruitment analytics">
    <h2>Recruitment analytics</h2>
    <form onSubmit={event => {
      event.preventDefault()
      const entries = [...new FormData(event.currentTarget)].filter(([, value]) => Boolean(value)).map(([key, value]) => [key, String(value)])
      setFilters(Object.fromEntries(entries)); setJobOffset(0); setAssessmentOffset(0)
    }}>
      <div className="job-fields">
        <div className="field"><label htmlFor="analytics-start">Start date (UTC)</label><input id="analytics-start" name="start" type="date" /></div>
        <div className="field"><label htmlFor="analytics-end">End date (UTC)</label><input id="analytics-end" name="end" type="date" /></div>
        <div className="field"><label htmlFor="analytics-job-search">Search jobs for filter</label><input id="analytics-job-search" type="search" maxLength={200}
          value={search} onChange={event => setSearch(event.target.value)} /></div>
        <div className="field"><label htmlFor="analytics-job">Filter by job</label><select id="analytics-job" name="job_id">
          <option value="">All jobs and unlinked interviews</option>{jobs.data?.items.map(job => <option value={job.id} key={job.id}>{job.title}</option>)}
        </select></div>
      </div>
      {jobs.isError && <Failure title="Job filter unavailable" retry={() => void jobs.refetch()}>{jobs.error.message}</Failure>}
      <button className="button secondary">Apply analytics filters</button>
    </form>
    {dashboard.isPending ? <Loading>Loading recruitment metrics…</Loading> : dashboard.isError ?
      <Failure title="Could not load recruitment analytics" retry={() => void dashboard.refetch()}>{dashboard.error.message}</Failure> : values && <>
        <p className="job-section muted">{dashboard.data.start} through {dashboard.data.end} UTC. Jobs and workspace profiles are current totals.</p>
        <dl className="job-stats job-section">{([
          ['Total jobs', values.total_jobs], ['Active jobs', values.active_jobs], ['Unique profiles', values.candidates],
          ['Applications', values.applications], ['Invitations issued', values.invitations], ['Interviews initialized', values.initialized],
          ['Interviews completed', values.completed], ['Completion rate', values.completion_rate === null ? 'Unavailable' : `${(values.completion_rate * 100).toFixed(1)}%`],
        ] as const).map(([key, value]) => <div key={key}><dt>{key}</dt><dd>{value}</dd></div>)}</dl>
        <p className="muted">Completion rate uses invitations in the date range with recorded starts. Each interview attempt counts separately.</p>
        {values.terminal_missing_start > 0 && <p>{values.terminal_missing_start} finished interviews lack a persisted start and are excluded from the rate.</p>}
        <div className="job-fields job-section"><div><h3>Recruitment stages</h3>
          {!values.applications && <p>No applications in this range.</p>}
          <ul className="analytics-bars">{['no_decision', 'under_review', 'shortlisted', 'rejected', 'withdrawn'].map(stage => <li key={stage}>
            <span>{displayLabel(stage)}</span><meter max={values.applications || 1} value={dashboard.data.stages[stage] ?? 0} aria-label={displayLabel(stage)} />
            <strong>{dashboard.data.stages[stage] ?? 0}</strong></li>)}</ul></div>
          <div><h3>Recorded interview completions</h3><p className="muted">Dated completion events for linked applications.</p>
            {dashboard.data.trend.length ? <ul className="analytics-bars">{dashboard.data.trend.map(day => <li key={day.day}>
              <span>{day.day}</span><meter max={Math.max(...dashboard.data.trend.map(value => value.completed))} value={day.completed} aria-label={day.day} />
              <strong>{day.completed}</strong></li>)}</ul> : <p>No dated completion events in this range.</p>}</div></div>
        <div className="job-section"><h3>Job summaries</h3>
          {dashboard.data.jobs.length ? <ul className="job-list">{dashboard.data.jobs.map(job => <li key={job.id}>
            <div><Link className="job-link" to={`/jobs/${job.id}`}>{job.title}</Link><p>{job.applications} applications · {job.candidates} profiles</p></div>
            <p>{job.completed} completed · {job.initialized} initialized · {job.shortlisted} shortlisted</p></li>)}</ul> : <Empty title="No jobs in this view" />}
          <Pages offset={jobOffset} more={dashboard.data.more_jobs} update={setJobOffset} />
        </div>
        <div className="job-section"><h3>Recent recruitment activity</h3>
          {dashboard.data.activity.length ? <ul className="job-list">{dashboard.data.activity.map((event, index) => <li key={`${event.occurred_at}-${index}`}>
            <Link to={`/candidates/${event.candidate_id}${event.application_id ? `#application-${event.application_id}` : ''}`}>{displayLabel(event.event)}</Link>
            <span>{formatDate(event.occurred_at)}{event.job_id && <> · <Link to={`/jobs/${event.job_id}`}>Job</Link></>}</span>
          </li>)}</ul> : <p>No recorded activity in this range.</p>}
        </div>
      </>}
    <div className="job-section"><h3>Assessment distributions</h3><p className="muted">Persisted scores grouped by job configuration and evaluator. Missing scores are excluded from distributions.</p>
      {assessment.isPending ? <Loading>Loading assessment metrics…</Loading> : assessment.isError ?
        <Failure title="Could not load assessment analytics" retry={() => void assessment.refetch()}>{assessment.error.message}</Failure> : <>
          <dl className="job-stats">{['completed', 'incomplete', 'missing_overall', 'missing_transcript', 'without_scored_turns', 'unscored_turns',
            'turns_missing_rating', 'scored_without_criterion_evidence', 'overall_excluded_from_distribution'].map(key =>
            <div key={key}><dt>{displayLabel(key)}</dt><dd>{assessment.data.coverage[key] ?? 0}</dd></div>)}</dl>
          {assessment.data.methods.length > 0 && <ul>{assessment.data.methods.map(method => <li key={`${method.method}-${method.version}`}>
            {method.method} / {method.version}: {method.turns} scored turns</li>)}</ul>}
          {!assessment.data.groups.length && <p>No finished assessments in this range.</p>}
          {assessment.data.groups.map((group, index) => <details key={`${group.job_id}-${group.job_version}-${index}`} className="job-section">
            <summary>{group.title} · {group.job_version ? `Job version ${group.job_version}` : 'Unverified configuration'} · {group.evaluation} · {displayLabel(group.outcome.toLowerCase())} · {group.sessions} sessions</summary>
            <h4>Overall score</h4><Distribution bins={group.overall} />
            {group.competencies.map(item => <div key={`${item.name}-${item.method}-${item.version}`}><h4>{item.name} · {item.method} / {item.version}</h4>
              <Distribution bins={item.bins} /></div>)}
          </details>)}
          <Pages offset={assessmentOffset} more={assessment.data.more_groups} update={setAssessmentOffset} />
        </>}
    </div>
  </section>
}
