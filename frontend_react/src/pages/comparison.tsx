import { useMutation, useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { Link, useParams } from 'react-router'
import { Empty, Failure, Loading, PageTitle } from '../components/ui'
import type { ComparisonItem, Selection } from '../features/analytics'
import { useAuth } from '../features/auth'
import { displayLabel } from '../features/jobs'
import { formatDate, statusLabel } from '../features/sessions'

type Selected = Selection & { name: string }

export function ComparisonPage() {
  const { id = '' } = useParams()
  return <ComparisonWorkspace key={id} job={id} />
}

function ComparisonWorkspace({ job }: { job: string }) {
  const { api } = useAuth()
  const [offset, setOffset] = useState(0)
  const [selected, setSelected] = useState<Selected[]>([])
  const details = useQuery({ queryKey: ['comparison-job', job], queryFn: ({ signal }) => api!.job(job, signal) })
  const options = useQuery({ queryKey: ['comparison-options', job, offset], queryFn: ({ signal }) => api!.comparisonOptions(job, offset, signal) })
  const result = useMutation({ mutationFn: (picks: Selected[]) => api!.compare(job,
    picks.map(({ application_id, reference }) => ({ application_id, reference }))) })

  function update(picks: Selected[]) { setSelected(picks); result.reset() }
  function toggle(id: string, name: string) {
    const existing = selected.some(item => item.application_id === id)
    if (existing) update(selected.filter(item => item.application_id !== id))
    else if (selected.length < 4) update([...selected, { application_id: id, name, reference: null }])
  }

  return <>
    <PageTitle eyebrow="Jobs" title="Candidate comparison" description={details.data?.title ?? 'Compare applications for this job.'}
      action={<Link className="button secondary" to={`/jobs/${job}`}>Back to job</Link>} />
    <section className="panel form-panel"><h2>Select applications</h2>
      <p className="muted">Choose up to four applications, then choose the interview attempt for each. Review evidence and interview context alongside scores.</p>
      {details.isError && <Failure title="Job unavailable" retry={() => void details.refetch()}>{details.error.message}</Failure>}
      {options.isPending ? <Loading>Loading applications…</Loading> : options.isError ?
        <Failure title="Could not load applications" retry={() => void options.refetch()}>{options.error.message}</Failure> : <>
          {options.data.items.length ? <ul className="job-list">{options.data.items.map(item => {
            const checked = selected.some(value => value.application_id === item.id)
            return <li key={item.id}><label><input type="checkbox" checked={checked} disabled={result.isPending || (!checked && selected.length >= 4)}
              onChange={() => toggle(item.id, item.name)} /> {item.name || 'Unnamed candidate'}</label>
              <Link to={`/candidates/${item.candidate_id}#application-${item.id}`}>Open application</Link></li>
          })}</ul> : <Empty title="No applications to compare" />}
          {(offset > 0 || options.data.more) && <div className="job-actions">
            <button className="button secondary" disabled={!offset} onClick={() => setOffset(offset - 20)}>Previous applications</button>
            <button className="button secondary" disabled={!options.data.more} onClick={() => setOffset(offset + 20)}>Next applications</button>
          </div>}
        </>}
      {selected.map(item => <AttemptPicker key={item.application_id} job={job} selected={item} disabled={result.isPending}
        onRemove={() => toggle(item.application_id, item.name)} onSelect={reference => update(selected.map(value =>
          value.application_id === item.application_id ? { ...value, reference } : value))} />)}
      <button className="button primary" disabled={!selected.length || result.isPending} onClick={() => result.mutate(selected)}>
        {result.isPending ? 'Loading comparison…' : `Compare selected (${selected.length})`}</button>
      {result.isError && <Failure title="Could not compare these applications">{result.error.message}</Failure>}
    </section>
    {result.data && <section className="panel form-panel job-section"><h2>Comparison evidence</h2>
      <p>Recruitment decisions are separate from the assessment excerpts shown here. Open a full report for the complete transcript.</p>
      {result.data.warnings.length > 0 && <div role="status" className="job-section"><h3>Compatibility and coverage</h3><ul>
        {result.data.warnings.map(warning => <li key={warning}>{warning}</li>)}</ul></div>}
      <div className="comparison-scroll" tabIndex={0} role="region" aria-label="Scrollable candidate comparison">
        <table className="comparison-table"><caption>Selected applications and interview attempts</caption><thead><tr>
          <th scope="col">Detail</th>{result.data.items.map(item => <th scope="col" key={item.id}><Link
            to={`/candidates/${item.candidate_id}#application-${item.id}`}>{item.name || 'Unnamed candidate'}</Link></th>)}
        </tr></thead><tbody>
          <tr><th scope="row">Recruiter decision</th>{result.data.items.map(item => <td key={item.id}>{item.decision ? displayLabel(item.decision) : 'No decision recorded'}</td>)}</tr>
          <tr><th scope="row">Selected attempt</th>{result.data.items.map(item => <td key={item.id}>{item.attempt ? <>
            {statusLabel(item.attempt.status)} · {formatDate(item.attempt.created_at)}<br /><Link to={`/interviews/${item.attempt.reference}`}>View full report</Link>
          </> : 'No attempt selected'}</td>)}</tr>
          <tr><th scope="row">Interview settings</th>{result.data.items.map(item => <td key={item.id}><Settings item={item} /></td>)}</tr>
          <tr><th scope="row">Scoring and competencies</th>{result.data.items.map(item => <td key={item.id}><Scores item={item} /></td>)}</tr>
          <tr><th scope="row">Assessment evidence</th>{result.data.items.map(item => <td key={item.id}><Evidence item={item} /></td>)}</tr>
          <tr><th scope="row">Recruiter notes</th>{result.data.items.map(item => <td key={item.id}>{item.notes.length ? <ul className="comparison-notes">
            {item.notes.map((note, index) => <li key={`${note.created_at}-${index}`}><small>{note.application_specific ? 'Application note' : 'Candidate note'} · {formatDate(note.created_at)}</small>
              <p className="job-description">{note.body}</p></li>)}</ul> : 'No active notes for this application'}</td>)}</tr>
        </tbody></table>
      </div>
    </section>}
  </>
}

function AttemptPicker({ job, selected, onSelect, onRemove, disabled }: { job: string; selected: Selected; disabled: boolean;
  onSelect: (value: string | null) => void; onRemove: () => void }) {
  const { api } = useAuth()
  const [offset, setOffset] = useState(0)
  const query = useQuery({ queryKey: ['comparison-attempts', job, selected.application_id, offset], queryFn: ({ signal }) =>
    api!.comparisonAttempts(job, selected.application_id, offset, signal) })
  const name = selected.name || 'Unnamed candidate'
  return <fieldset className="job-section" disabled={disabled}><legend>{name}</legend>
    <div className="field"><label htmlFor={`attempt-${selected.application_id}`}>Interview attempt for {name}</label>
      <select id={`attempt-${selected.application_id}`} value={selected.reference ?? ''} onChange={event => onSelect(event.target.value || null)}>
        <option value="">No attempt selected</option>
        {selected.reference && !query.data?.items.some(item => item.reference === selected.reference) && <option value={selected.reference}>Previously selected attempt</option>}
        {query.data?.items.map(item => <option key={item.reference} value={item.reference}>{statusLabel(item.status)} · {formatDate(item.created_at)}</option>)}
      </select></div>
    {query.isPending && <p role="status">Loading attempts…</p>}
    {query.isError && <Failure title="Could not load attempts" retry={() => void query.refetch()}>{query.error.message}</Failure>}
    {query.data?.items.length === 0 && <p>No finished interview attempts.</p>}
    <div className="job-actions">
      {offset > 0 && <button className="button secondary" onClick={() => setOffset(offset - 20)}>Previous attempts</button>}
      {query.data?.more && <button className="button secondary" onClick={() => setOffset(offset + 20)}>Next attempts</button>}
      <button className="button secondary" onClick={onRemove}>Remove {name}</button>
    </div>
  </fieldset>
}

function Settings({ item }: { item: ComparisonItem }) {
  const attempt = item.attempt
  if (!attempt) return 'No attempt selected'
  const config = attempt.configuration
  return <><p>{attempt.issued_role} · {attempt.strategy}</p>{config ? <ul>
    <li>Job version {attempt.job_version ?? 'unknown'}</li><li>Duration {config.duration_minutes ?? 'unknown'} minutes</li>
    <li>Difficulty {config.difficulty ?? 'unknown'}</li><li>Competencies {config.competencies?.join(', ') || 'unknown'}</li>
    <li>Required skills {config.required_skills?.join(', ') || 'none recorded'}</li>
  </ul> : <p>Historical settings unavailable.</p>}</>
}

function Scores({ item }: { item: ComparisonItem }) {
  const attempt = item.attempt
  if (!attempt) return 'No attempt selected'
  return <><p>{attempt.score === null ? 'Overall score unavailable' : `Overall ${attempt.score}/10`}</p>
    <p>{attempt.methods.map(pair => pair.join(' / ')).join(', ') || 'No evaluator metadata recorded'}</p>
    {Object.entries(attempt.competencies).length ? <ul>{Object.entries(attempt.competencies).map(([name, score]) => <li key={name}>
      {name}: {score}/10{attempt.weights[name]?.length > 0 && <small> · {attempt.weights[name].map(([criterion, weight]) => `${criterion} ${weight}%`).join(', ')}</small>}
    </li>)}</ul> : <p>No scored primary competencies.</p>}</>
}

function Evidence({ item }: { item: ComparisonItem }) {
  if (!item.attempt?.evidence.length) return 'No recorded evidence available'
  return <>{item.attempt.evidence.map((turn, index) => <details key={index}>
    <summary>{turn.competency ?? `Turn ${index + 1}`} · {turn.score === null ? displayLabel(turn.status) : `${turn.score}/10`}</summary>
    <p className="job-description">{turn.question}</p><p className="job-description">{turn.answer || 'No recorded response'}</p>
    {turn.feedback && <p className="job-description">{turn.feedback}</p>}
    {turn.criterion_evidence.map((quote, i) => <blockquote key={i}>{quote}</blockquote>)}
  </details>)}{item.attempt.more_evidence && <p>Open the full report for remaining turns.</p>}</>
}
