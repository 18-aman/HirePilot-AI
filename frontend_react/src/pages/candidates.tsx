import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { Link, useLocation, useNavigate, useParams } from 'react-router'
import { Empty, Failure, PageTitle } from '../components/ui'
import { useAuth } from '../features/auth'
import { candidateKey, candidatesKey, profileFields, sources, transitions } from '../features/candidates'
import type { Application, Candidate, Decision } from '../features/candidates'
import { displayLabel, splitLabels } from '../features/jobs'
import { formatDate, statusLabel } from '../features/sessions'
import { CandidateReview, reviewKey, tagsKey } from './recruiter-review'
import { ConfirmDialog } from '../components/confirm-dialog'

const pageSize = 20
const label = (candidate: { full_name: string; email: string }) => candidate.full_name || candidate.email
const path = (id: string) => '/candidates/' + id

export function CandidatesPage() {
  const { api } = useAuth()
  const [search, setSearch] = useState('')
  const [status, setStatus] = useState('active')
  const [offset, setOffset] = useState(0)
  const [tag, setTag] = useState('')
  const tagQuery = useQuery({ queryKey: tagsKey, queryFn: ({ signal }) => api!.tags(signal) })
  const query = useQuery({ queryKey: [...candidatesKey, 'list', search, status, tag, offset], queryFn: ({ signal }) =>
    api!.candidates(new URLSearchParams({ q: search, status, ...(tag ? { tag_id: tag } : {}), limit: String(pageSize), offset: String(offset) }), signal) })
  return <>
    <PageTitle eyebrow="Recruitment" title="Candidates" description="Manage candidate profiles, applications, and interviews."
      action={<Link className="button primary" to="/candidates/new">Add candidate</Link>} />
    <section className="panel form-panel">
      <div className="job-fields">
        <div className="field"><label htmlFor="candidate-search">Search candidates</label><input id="candidate-search" type="search"
          maxLength={200} value={search} onChange={event => { setSearch(event.target.value); setOffset(0) }} /></div>
        <div className="field"><label htmlFor="candidate-filter">Profile status</label><select id="candidate-filter" value={status}
          onChange={event => { setStatus(event.target.value); setOffset(0) }}><option value="active">Active</option>
          <option value="archived">Archived</option><option value="all">All profiles</option></select></div>
        <div className="field"><label htmlFor="candidate-tag-filter">Filter by tag</label><select id="candidate-tag-filter" value={tag}
          onChange={event => { setTag(event.target.value); setOffset(0) }}><option value="">All tags</option>
          {tagQuery.data?.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}</select></div>
      </div>
      {tagQuery.isError && <Failure title="Could not load tag filters" retry={() => void tagQuery.refetch()}>{tagQuery.error.message}</Failure>}
      {query.isPending ? <p role="status">Loading candidates…</p> : query.isError ?
        <Failure title="Could not load candidates" retry={() => void query.refetch()}>{query.error.message}</Failure> : <>
          {query.data.items.length ? <ul className="job-list">{query.data.items.map(candidate => <li key={candidate.id}>
            <div><Link className="job-link" to={path(candidate.id)}>{label(candidate)}</Link>
              {candidate.current_role && <p className="muted">{candidate.current_role}</p>}</div>
            <span className="job-status">{candidate.archived ? 'Archived' : 'Active'}</span>
          </li>)}</ul> : <Empty title={search || tag || status !== 'active' ? 'No matching candidates' : 'No candidates yet'} />}
          {(offset > 0 || query.data.total > pageSize) && <div className="job-actions" aria-label="Candidate results pagination">
            <button className="button secondary" disabled={!offset} onClick={() => setOffset(offset - pageSize)}>Previous</button>
            <button className="button secondary" disabled={offset + pageSize >= query.data.total} onClick={() => setOffset(offset + pageSize)}>Next</button>
          </div>}
        </>}
    </section>
  </>
}

export function CandidateProfilePage({ edit = false }: { edit?: boolean }) {
  const { api } = useAuth()
  const { id = '' } = useParams()
  const query = useQuery({ queryKey: candidateKey(id), queryFn: ({ signal }) => api!.candidate(id, signal) })
  if (query.isPending) return <p role="status">Loading candidate…</p>
  if (query.isError) return <Failure title="Candidate unavailable" retry={() => void query.refetch()}>{query.error.message}</Failure>
  return edit ? <CandidateEditor key={id} candidate={query.data} /> : <CandidateProfile key={id} candidate={query.data} />
}

export function CandidateEditor({ candidate }: { candidate?: Candidate }) {
  const { api } = useAuth()
  const cache = useQueryClient()
  const navigate = useNavigate()
  const [original, setOriginal] = useState(candidate)
  const [notice, setNotice] = useState('')
  const save = useMutation({ mutationFn: (data: FormData) => {
    const values = Object.fromEntries(data)
    const parsed = profileFields.safeParse({ ...values, technical_skills: splitLabels(String(values.technical_skills)) })
    if (!parsed.success) throw Error(parsed.error.issues.map(issue => `${displayLabel(String(issue.path[0]))} — ${issue.message}`).join(' '))
    return original ? api!.editCandidate(original.id, { ...parsed.data, version: original.version }) : api!.createCandidate(parsed.data)
  }, onSuccess: value => {
    cache.setQueryData(candidateKey(value.id), value)
    void cache.invalidateQueries({ queryKey: candidatesKey })
    void navigate(path(value.id), { state: { candidateSaved: true } })
  } })
  function submit(event: FormEvent<HTMLFormElement>) { event.preventDefault(); save.mutate(new FormData(event.currentTarget)) }
  if (candidate?.archived) return <Failure title="Archived profiles are read-only"><Link to={path(candidate.id)}>Return to profile</Link></Failure>
  return <>
    <PageTitle eyebrow="Candidates" title={candidate ? 'Edit candidate' : 'Add candidate'} description="Enter the candidate's contact and professional information." />
    <section className="panel form-panel">
      {save.isError && <Failure title="Could not save candidate">{save.error.message}{' '}
        {candidate && <button type="button" className="button secondary" onClick={async () => {
          try { setOriginal(await api!.candidate(candidate.id)); setNotice('Latest profile loaded. Review it before saving.'); save.reset() }
          catch { setNotice('Could not reload the profile.') }
        }}>Reload profile</button>}</Failure>}
      {notice && <p role="status">{notice}</p>}
      <form key={original?.version ?? 0} onSubmit={submit}><fieldset disabled={save.isPending}>
        <div className="job-fields">
          <div className="field"><label htmlFor="full_name">Full name</label><input id="full_name" name="full_name" required maxLength={200} defaultValue={original?.full_name} /></div>
          <div className="field"><label htmlFor="email">Email</label><input id="email" name="email" type="email" required maxLength={254} defaultValue={original?.email} /></div>
          <div className="field"><label htmlFor="phone">Phone (optional)</label><input id="phone" name="phone" type="tel" maxLength={40} defaultValue={original?.phone} /></div>
          <div className="field"><label htmlFor="current_role">Current role</label><input id="current_role" name="current_role" maxLength={200} defaultValue={original?.current_role} /></div>
        </div>
        <div className="job-fields">
          <div className="field"><label htmlFor="experience">Experience</label><textarea id="experience" name="experience" rows={4} maxLength={4000} defaultValue={original?.experience} /></div>
          <div className="field"><label htmlFor="education">Education</label><textarea id="education" name="education" rows={4} maxLength={4000} defaultValue={original?.education} /></div>
        </div>
        <div className="field"><label htmlFor="technical_skills">Technical skills (one per line)</label><textarea id="technical_skills" name="technical_skills" rows={4} defaultValue={original?.technical_skills.join('\n')} /></div>
        <div className="job-actions"><button className="button primary" type="submit">{save.isPending ? 'Saving…' : 'Save candidate'}</button>
          <Link className="button secondary" to={candidate ? path(candidate.id) : '/candidates'}>Cancel</Link></div>
      </fieldset></form>
    </section>
  </>
}

function CandidateProfile({ candidate }: { candidate: Candidate }) {
  const { api } = useAuth()
  const cache = useQueryClient()
  const location = useLocation()
  const [notice, setNotice] = useState(location.state?.candidateSaved ? 'Candidate saved.' : '')
  const [confirmArchive, setConfirmArchive] = useState(false)
  const key = [...candidateKey(candidate.id), 'applications']
  const query = useQuery({ queryKey: key, queryFn: ({ signal }) => api!.applications(candidate.id, signal) })
  const archive = useMutation({ mutationFn: () => api!.archiveCandidate(candidate.id, candidate.version), onSuccess: value => {
    cache.setQueryData(candidateKey(value.id), value)
    void cache.invalidateQueries({ queryKey: candidatesKey })
    setNotice('Candidate archived. Historical records are still available.')
  } })
  return <>
    <Link to="/candidates">All candidates</Link>
    <PageTitle eyebrow="Candidates" title={label(candidate)} description={candidate.current_role}
      action={!candidate.archived ? <Link className="button secondary" to={path(candidate.id) + '/edit'}>Edit candidate</Link> : undefined} />
    {notice && <p role="status">{notice}</p>}
    {archive.isError && <Failure title="Could not archive candidate" retry={() => void cache.invalidateQueries({ queryKey: candidateKey(candidate.id) })}>{archive.error.message}</Failure>}
    <section className="panel form-panel"><h2>Profile</h2>
      <dl className="job-fields"><div><dt>Email</dt><dd>{candidate.email}</dd></div>
        {candidate.phone && <div><dt>Phone</dt><dd>{candidate.phone}</dd></div>}
        {candidate.experience && <div><dt>Experience</dt><dd className="job-description">{candidate.experience}</dd></div>}
        {candidate.education && <div><dt>Education</dt><dd className="job-description">{candidate.education}</dd></div>}
        {candidate.technical_skills.length > 0 && <div><dt>Technical skills</dt><dd>{candidate.technical_skills.join(', ')}</dd></div>}</dl>
      {candidate.archived ? <span className="job-status">Archived</span> : <button className="button secondary" disabled={archive.isPending}
        onClick={() => setConfirmArchive(true)}>Archive candidate</button>}
      {confirmArchive && <ConfirmDialog title="Archive this candidate?" description="Their profile becomes read-only and their application history remains available."
        confirmLabel="Confirm archive" onCancel={() => setConfirmArchive(false)} onConfirm={() => { setConfirmArchive(false); archive.mutate() }} />}
    </section>
    <section className="panel form-panel job-section"><h2>Applications and interviews</h2>
      {!candidate.archived && <Associate candidateId={candidate.id} onLinked={() => { setNotice('Application linked.'); void query.refetch() }} />}
      {query.isPending ? <p role="status">Loading applications…</p> : query.isError ?
        <Failure title="Could not load applications" retry={() => void query.refetch()}>{query.error.message}</Failure> :
        query.data.length ? query.data.map(item => <ApplicationCard key={item.id} candidate={candidate} item={item} refresh={() => void query.refetch()} />)
          : <Empty title="No applications yet" />}
    </section>
    <CandidateReview candidate={candidate} applications={query.data ?? []} />
  </>
}

function Associate({ candidateId, onLinked }: { candidateId: string; onLinked: () => void }) {
  const { api } = useAuth()
  const [search, setSearch] = useState('')
  const [job, setJob] = useState('')
  const [source, setSource] = useState('recruiter')
  const query = useQuery({ queryKey: ['jobs', 'candidate-association', search], queryFn: ({ signal }) =>
    api!.jobs(new URLSearchParams({ status: 'active', q: search, limit: '20' }), signal) })
  const add = useMutation({ mutationFn: () => api!.linkApplication(candidateId, job, source), onSuccess: onLinked })
  return <form onSubmit={event => { event.preventDefault(); if (job) add.mutate() }}>
    <div className="job-fields">
      <div className="field"><label htmlFor="association-search">Search active jobs</label><input id="association-search" type="search" value={search}
        maxLength={200} onChange={event => { setSearch(event.target.value); setJob('') }} /></div>
      <div className="field"><label htmlFor="association-job">Job</label><select id="association-job" required value={job} onChange={event => setJob(event.target.value)}>
        <option value="">{query.isPending ? 'Loading jobs…' : 'Select a job'}</option>
        {query.data?.items.map(item => <option key={item.id} value={item.id}>{item.title}</option>)}</select></div>
      <div className="field"><label htmlFor="association-source">Application source</label><select id="association-source" value={source}
        onChange={event => setSource(event.target.value)}>{sources.map(item => <option key={item} value={item}>{displayLabel(item)}</option>)}</select></div>
    </div>
    {query.isError && <Failure title="Could not load jobs" retry={() => void query.refetch()}>{query.error.message}</Failure>}
    {add.isError && <Failure title="Could not link application">{add.error.message}</Failure>}
    <button className="button secondary" disabled={!job || add.isPending} type="submit">Link to job</button>
  </form>
}

function ApplicationCard({ candidate, item, refresh }: { candidate: Candidate; item: Application; refresh: () => void }) {
  const { api } = useAuth()
  const cache = useQueryClient()
  const { hash } = useLocation()
  const anchor = useRef<HTMLElement>(null)
  const sectionId = `application-${item.id}`
  useEffect(() => { if (hash === `#${sectionId}`) anchor.current?.focus() }, [hash, sectionId])
  const [decision, setDecision] = useState<Decision | ''>('')
  const [confirmation, confirmDecision] = useState<Decision | null>(null)
  const [reason, setReason] = useState('')
  const [notice, setNotice] = useState('')
  const save = useMutation({ mutationFn: (status: Decision) => api!.setDecision(candidate.id, item.id, status, item.version, reason.trim()),
    onSuccess: () => { setDecision(''); setReason(''); setNotice('Recruitment status updated.'); refresh()
      void cache.invalidateQueries({ queryKey: reviewKey(candidate.id) }); void cache.invalidateQueries({ queryKey: ['job-review', item.job_id] }) } })
  const stage = item.decision ?? 'new'
  const options = transitions[stage]
  const finished = item.interviews.some(interview => ['COMPLETED', 'INCOMPLETE'].includes(interview.status))
  const canInvite = !candidate.archived && !['withdrawn', 'rejected'].includes(stage) && item.job_status === 'active'
    && !item.interviews.some(interview => interview.status === 'IN_PROGRESS' ||
      (interview.status === 'PENDING' && Date.parse(interview.created_at) + 86_400_000 > Date.now()))
  return <article className="job-section" id={sectionId} ref={anchor} tabIndex={-1}>
    <h3><Link to={`/jobs/${item.job_id}`}>{item.title}</Link></h3>
    <p className="muted">{displayLabel(item.source)} · {formatDate(item.applied_at)}</p>
    <dl className="job-fields job-section"><div><dt>Interview progress</dt><dd>{item.progress === 'new' ? 'New application' : displayLabel(item.progress)}</dd></div>
      <div><dt>Recruitment decision</dt><dd>{item.decision ? displayLabel(item.decision) : 'Pending recruiter review'}</dd></div></dl>
    {canInvite && <Link className="button secondary" to={`/jobs/${item.job_id}/invite?candidate=${candidate.id}${finished ? '&repeat=1' : ''}`}>
      {finished ? 'Invite for repeat interview' : 'Invite candidate'}</Link>}
    {!candidate.archived && options.length > 0 && <form className="job-actions" onSubmit={event => {
      event.preventDefault()
      if (!decision) return
      if (decision === 'under_review' && stage !== 'rejected') save.mutate(decision)
      else confirmDecision(decision)
    }}>
      <div className="field"><label htmlFor={`decision-${item.id}`}>Recruitment status</label><select id={`decision-${item.id}`} value={decision}
        onChange={event => setDecision(event.target.value as Decision)}><option value="">Choose status</option>
        {options.map(option => <option key={option} value={option}>{displayLabel(option)}</option>)}</select></div>
      <div className="field"><label htmlFor={`reason-${item.id}`}>Decision reason{stage === 'rejected' ? ' (required)' : ' (optional)'}</label>
        <input id={`reason-${item.id}`} value={reason} maxLength={1000} required={stage === 'rejected'} onChange={event => setReason(event.target.value)} /></div>
      <button className="button secondary" disabled={!decision || save.isPending || (stage === 'rejected' && !reason.trim())}>Save status</button>
    </form>}
    {confirmation && <ConfirmDialog title="Confirm recruitment decision" description={`Record “${displayLabel(confirmation)}” for this application? The decision will be added to its history.`}
      confirmLabel="Confirm decision" onCancel={() => confirmDecision(null)} onConfirm={() => { confirmDecision(null); save.mutate(confirmation) }} />}
    {notice && <p role="status">{notice}</p>}
    {save.isError && <Failure title="Could not update recruitment status" retry={refresh}>{save.error.message}</Failure>}
    <h4>Interview history</h4>
    {item.interviews.length ? <ul className="job-list">{item.interviews.map(interview => <li key={interview.reference}>
      <span>{statusLabel(interview.status)} · {formatDate(interview.created_at)}</span>
      {['COMPLETED', 'INCOMPLETE'].includes(interview.status) && <Link to={`/interviews/${interview.reference}`}>View report</Link>}
    </li>)}</ul> : <p>No interviews yet.</p>}
    <details className="job-section"><summary>Status history</summary>
      <ol>{item.history.map((event, index) => <li key={`${event.occurred_at}-${index}`}>{displayLabel(event.status)} · {formatDate(event.occurred_at)}
        {event.reason && <p className="job-description">{event.reason}</p>}</li>)}</ol>
    </details>
  </article>
}
