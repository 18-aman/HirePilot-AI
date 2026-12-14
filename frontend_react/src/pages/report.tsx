import { ArrowLeft, BookOpen, ClipboardCheck, ShieldAlert } from 'lucide-react'
import { Link, useParams } from 'react-router'
import { useQuery } from '@tanstack/react-query'
import { formatDate } from '../features/sessions'
import { useAuth } from '../features/auth'
import { ApiError } from '../services/api'
import { list, normalizeTurn, rating, record, records, safeSourceUrl, scoringLabel, text } from '../features/reports'
import { Empty, Failure, Loading, PageTitle, StatusBadge } from '../components/ui'

function Turn({ value, index }: { value: ReturnType<typeof normalizeTurn>; index: number }) {
  const { question, answer, feedback, grounding, criteria } = value
  return <article className="turn">
    <div className="turn-header"><p className="eyebrow">Question {index + 1}{value.followUp ? ' / Follow-up' : ''}</p>
      <span className="chip">{value.rating !== undefined ? `${value.rating}/10` : value.status === 'unscored' ? 'Unscored' : 'Score unavailable'}</span></div>
    <h3>{question ?? 'Question unavailable'}</h3>
    {value.competency && <p className="muted">{value.competency}{value.followUp ? ' / Excluded from the final score' : ''}</p>}
    <div className="answer"><strong>Candidate response</strong><p>{answer ?? 'Unanswered'}</p></div>
    {feedback && <div className="answer"><strong>Evaluator feedback</strong><p>{feedback}</p></div>}
    {(value.mode || value.method || value.version || value.rubricStatus || value.outcome) && <ul className="metadata">
      {scoringLabel(value.method) && <li>{scoringLabel(value.method)}</li>}
      {value.mode && <li>Interview mode: {value.mode}</li>}
      {value.version && <li>Evaluator version: {value.version}</li>}
      {value.rubricStatus === 'review_required' && <li>Rubric review required</li>}
      {value.outcome && <li>Outcome: {value.outcome.replaceAll('_', ' ')}</li>}
    </ul>}
    {criteria.length > 0 && <details><summary>Criterion assessments and answer evidence</summary>
      <ul className="evidence-list">{criteria.map((item, i) => <li key={i}>
        <strong>{text(item.concept) ?? text(item.criterion_id) ?? 'Criterion'}{rating(item.score) !== undefined ? ` / ${item.score}/4` : ''}
          {rating(item.weight) !== undefined ? ` / ${item.weight}% weight` : ''}</strong>
        {text(item.status) && <p className="muted">{text(item.status)?.replaceAll('_', ' ')}</p>}
        {text(item.explanation) && <p>{text(item.explanation)}</p>}
        {records(item.evidence).map((entry, quoteIndex) => text(entry.quote) && <blockquote key={quoteIndex}>
          <small>{entry.source === 'previous_answer' ? 'Previous answer' : 'Answer'}</small><p>{text(entry.quote)}</p>
        </blockquote>)}
        {list(item.missing_or_incorrect).map((line, detailIndex) => <p key={detailIndex} className="muted">{line}</p>)}
      </li>)}</ul>
    </details>}
    {Object.keys(grounding).length > 0 && <details><summary>Question sources and provenance</summary>
      <p className="muted">{text(grounding.status)?.replaceAll('_', ' ')}{text(grounding.reason) ? ` / ${text(grounding.reason)?.replaceAll('_', ' ')}` : ''}</p>
      {text(record(grounding.profile).version) && <p>Retrieval profile: {text(record(grounding.profile).version)}</p>}
      {text(record(grounding.profile).corpus) && <p className="break-all">Corpus fingerprint: {text(record(grounding.profile).corpus)}</p>}
      {text(record(grounding.reviewed_question).document_id) && <p>Reviewed question source: {text(record(grounding.reviewed_question).document_id)}
        {text(record(grounding.reviewed_question).revision) ? ` / Revision ${text(record(grounding.reviewed_question).revision)}` : ''}</p>}
      <ul className="evidence-list">{records(grounding.citations).map((entry, i) => {
        const source = record(entry.source)
        const url = safeSourceUrl(source.source_url)
        return <li key={i}><strong>{text(entry.chunk_id) ?? 'Source'}</strong>
          {text(source.revision) && <p>Revision: {text(source.revision)}</p>}
          {text(source.review_status) && <p>Review status: {text(source.review_status)}</p>}
          {text(source.license) && <p>License: {text(source.license)}</p>}
          {text(source.attribution) && <p>{text(source.attribution)}</p>}
          {text(entry.content_sha256) && <p className="break-all">Content SHA-256: {text(entry.content_sha256)}</p>}
          {text(entry.quote) && <blockquote>{text(entry.quote)}</blockquote>}
          {url && <a href={url} rel="noreferrer" target="_blank">Visit verification reference</a>}
        </li>
      })}</ul>
    </details>}
  </article>
}

export function ReportPage() {
  const { reference = '' } = useParams()
  const { api } = useAuth()
  const validReference = /^[a-f0-9]{64}$/.test(reference)
  const query = useQuery({ queryKey: ['interview-report', reference], enabled: validReference,
    queryFn: ({ signal }) => api!.interviewReport(reference, signal) })
  const item = query.data
  const back = <Link to="/interviews" className="button secondary"><ArrowLeft size={16} aria-hidden="true" /> Interview history</Link>
  if (validReference && query.isPending) return <Loading>Loading assessment report...</Loading>
  if (query.isError && !(query.error instanceof ApiError && query.error.status === 404)) {
    return <Failure title="Could not load assessment report" retry={() => void query.refetch()}>{query.error.message}</Failure>
  }
  if (!item) return <section className="panel"><Empty title="Report unavailable">It may have been removed or you may not have access.</Empty>
    <div className="panel-footer">{back}</div></section>
  const turns = (item.transcript ?? []).map(normalizeTurn)
  const primary = turns.filter((turn) => turn.competency && !turn.followUp)
  const finalScore = item.final_score && item.final_score !== 'N/A' ? item.final_score : 'Unavailable'
  return <>
    <PageTitle eyebrow="Assessment report" title={item.name || item.email || 'Candidate'}
      description={item.role_name || 'Technical interview'} action={back} />
    <section className="panel report-summary" aria-label="Assessment summary">
      <div><span className="muted">Technical score</span><strong>{finalScore}</strong></div>
      <div><span className="muted">Interview status</span><StatusBadge status={item.status} /></div>
      <div><span className="muted">Session created</span><time dateTime={item.created_at}>{formatDate(item.created_at)}</time></div>
      {item.name && item.email && <div><span className="muted">Candidate email</span><span>{item.email}</span></div>}
    </section>
    {item.status === 'INCOMPLETE' && <p className="alert info" role="status">This interview is incomplete. Some competencies or evaluations may be missing.</p>}
    <section className="panel report-card" aria-labelledby="competency-title">
      <div className="report-heading"><span className="heading-icon"><ClipboardCheck size={20} aria-hidden="true" /></span>
        <div><h2 id="competency-title">Technical competencies</h2><p>Primary question scores from this interview.</p></div></div>
      {primary.length ? <ul className="competencies">{primary.map((turn, i) => <li key={turn.id ?? i}>
        <div><strong>{turn.competency}</strong><span>{turn.rating !== undefined ? `${turn.rating}/10` : turn.status === 'unscored' ? 'Unscored' : 'Unavailable'}</span></div>
        {turn.rating !== undefined && <progress aria-label={`Score for ${turn.competency}`} max={10} value={turn.rating} />}
        {turn.method && <small>{scoringLabel(turn.method)}</small>}
      </li>)}</ul> : <p className="muted">Competency scores are unavailable for this report.</p>}
    </section>
    <section className="panel report-card" aria-labelledby="transcript-title">
      <div className="report-heading"><span className="heading-icon"><BookOpen size={20} aria-hidden="true" /></span>
        <div><h2 id="transcript-title">Interview transcript</h2><p>Questions, candidate answers, and persisted evaluations.</p></div></div>
      {turns.length ? turns.map((turn, i) => <Turn key={turn.id ?? i} value={turn} index={i} />)
        : <p className="muted">No transcript is available.</p>}
    </section>
    <section className="panel report-card" aria-labelledby="observations-title">
      <div className="report-heading"><span className="heading-icon"><ShieldAlert size={20} aria-hidden="true" /></span>
        <div><h2 id="observations-title">Proctoring observations</h2><p>Review these signals in context before drawing conclusions.</p></div></div>
      <p>Recorded trust indicator: {item.trust_score === null ? 'Unavailable' : `${item.trust_score}%`}</p>
      {item.proctor_flags?.length ? <ul className="flag-list">{item.proctor_flags.map((flag, i) => <li key={i}>{flag.replaceAll('_', ' ')}</li>)}</ul>
        : <p className="muted">{item.proctor_flags === null ? 'Observation data unavailable.' : 'No observations were recorded.'}</p>}
    </section>
  </>
}
