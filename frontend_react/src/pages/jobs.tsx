import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import type { FormEvent, ReactNode } from 'react'
import { Link, useLocation, useNavigate, useParams, useSearchParams } from 'react-router'
import { Empty, Failure, PageTitle } from '../components/ui'
import { useAuth } from '../features/auth'
import { arrangements, difficulties, displayLabel, employmentTypes, jobFields, jobKey, jobsKey,
  jobStatus, splitLabels, statusActions } from '../features/jobs'
import type { Job, JobStatus } from '../features/jobs'
import { ApiError } from '../services/api'
import { InvitePage } from './invite'
import { candidateKey, candidatesKey } from '../features/candidates'
import { JobReview } from './recruiter-review'

const pageSize = 20
const actionNames: Record<JobStatus, string> = { draft: 'Move to draft', active: 'Activate job', closed: 'Close job', archived: 'Archive job' }

export function JobsPage() {
  const { api } = useAuth()
  const [search, setSearch] = useState('')
  const [status, setStatus] = useState('')
  const [offset, setOffset] = useState(0)
  const jobs = useQuery({ queryKey: [...jobsKey, 'list', search, status, offset], queryFn: ({ signal }) =>
    api!.jobs(new URLSearchParams({ q: search, ...(status ? { status } : {}),
      offset: String(offset), limit: String(pageSize) }), signal) })
  return <>
    <PageTitle title="Jobs" eyebrow="Recruiter workspace" description="Manage roles, interview settings, and invitations."
      action={<Link className="button primary" to="/jobs/new">Create job</Link>} />
    <section className="panel form-panel">
      <div className="job-fields">
        <div className="field"><label htmlFor="job-search">Search jobs</label><input id="job-search" type="search" value={search}
          maxLength={200} onChange={event => { setSearch(event.target.value); setOffset(0) }} /></div>
        <div className="field"><label htmlFor="job-filter">Status</label><select id="job-filter" value={status}
          onChange={event => { setStatus(event.target.value); setOffset(0) }}><option value="">All statuses</option>
          {jobStatus.options.map(value => <option key={value} value={value}>{displayLabel(value)}</option>)}</select></div>
      </div>
      {jobs.isPending ? <p role="status">Loading jobs…</p> : jobs.isError ?
        <Failure title="Could not load jobs">{jobs.error.message} <button className="button secondary" onClick={() => void jobs.refetch()}>Retry</button></Failure> : <>
          {jobs.data.items.length === 0 ? <Empty title={search || status ? 'No matching jobs' : 'No jobs yet'} /> :
            <ul className="job-list">{jobs.data.items.map(job => <li key={job.id}>
              <div><Link to={`/jobs/${job.id}`} className="job-link">{job.title}</Link>
                <p className="muted">{[job.department, job.location, displayLabel(job.work_arrangement)].filter(Boolean).join(' · ')}</p></div>
              <span className="job-status" data-status={job.status}>{displayLabel(job.status)}</span>
            </li>)}</ul>}
          {(offset > 0 || jobs.data.total > pageSize) && <div className="job-actions" aria-label="Job results pagination">
            <button className="button secondary" disabled={offset === 0} onClick={() => setOffset(offset - pageSize)}>Previous</button>
            <button className="button secondary" disabled={offset + pageSize >= jobs.data.total} onClick={() => setOffset(offset + pageSize)}>Next</button>
          </div>}
        </>}
    </section>
  </>
}

function useJob() {
  const { id = '' } = useParams()
  const { api } = useAuth()
  return useQuery({ queryKey: jobKey(id), queryFn: ({ signal }) => api!.job(id, signal) })
}

function JobResource({ children }: { children: (job: Job) => ReactNode }) {
  const query = useJob()
  if (query.isPending) return <p role="status">Loading job…</p>
  if (query.isError) return <Failure title="Could not load the job">{query.error.message}{' '}
    <button className="button secondary" onClick={() => void query.refetch()}>Retry</button> <Link to="/jobs">All jobs</Link></Failure>
  return children(query.data)
}

export function JobDetailPage() { return <JobResource>{job => <JobDetail job={job} />}</JobResource> }
export function JobEditPage() { return <JobResource>{job => <JobEditor key={job.id} job={job} />}</JobResource> }
export function JobInvitePage() { return <JobResource>{job => job.status === 'active' ? <JobInviteOptions job={job} /> :
  <Failure title="Invitations unavailable">Only active jobs can issue invitations. <Link to={`/jobs/${job.id}`}>Return to job</Link></Failure>}</JobResource> }

function JobInviteOptions({ job }: { job: Job }) {
  const { api } = useAuth()
  const [query] = useSearchParams()
  const id = query.get('candidate') ?? ''
  const [search, setSearch] = useState('')
  const selected = useQuery({ queryKey: candidateKey(id), enabled: Boolean(id), queryFn: ({ signal }) => api!.candidate(id, signal) })
  const results = useQuery({ queryKey: [...candidatesKey, 'picker', search], enabled: !id && Boolean(search.trim()),
    queryFn: ({ signal }) => api!.candidates(new URLSearchParams({ q: search, limit: '10' }), signal) })
  if (id) {
    if (selected.isPending) return <p role="status">Loading candidate…</p>
    if (selected.isError || selected.data.archived) return <Failure title="Candidate unavailable"><Link to={`/jobs/${job.id}/invite`}>Choose another candidate</Link></Failure>
    return <InvitePage key={id} job={job} candidate={selected.data} repeat={query.get('repeat') === '1'} />
  }
  return <>
    <section className="panel form-panel job-section" aria-label="Select an existing candidate">
      <div className="field"><label htmlFor="existing-candidate">Find an existing candidate</label>
        <input id="existing-candidate" type="search" value={search} maxLength={200} onChange={event => setSearch(event.target.value)} /></div>
      {search.trim() && (results.isPending ? <p role="status">Searching candidates…</p> : results.isError ?
        <Failure title="Candidate search unavailable" retry={() => void results.refetch()}>{results.error.message}</Failure> :
        results.data.items.length ? <ul className="job-list">{results.data.items.map(candidate => <li key={candidate.id}>
          <Link to={`?candidate=${candidate.id}`}>{candidate.full_name || candidate.email}</Link>
        </li>)}</ul> : <p>No matching candidates.</p>)}
    </section>
    <InvitePage job={job} />
  </>
}

function JobDetail({ job }: { job: Job }) {
  const { api } = useAuth()
  const cache = useQueryClient()
  const detailKey = jobKey(job.id)
  const stats = useQuery({ queryKey: [...detailKey, 'stats'], queryFn: ({ signal }) => api!.jobStats(job.id, signal) })
  const location = useLocation()
  const [notice, setNotice] = useState(location.state?.jobSaved ? 'Job saved.' : '')
  const state = useMutation({ mutationFn: (status: JobStatus) => api!.changeJobStatus(job.id, status, job.version),
    onSuccess: updated => { cache.setQueryData(detailKey, updated); void cache.invalidateQueries({ queryKey: jobsKey });
      setNotice(`Job is now ${updated.status}.`) } })

  return <>
    <Link to="/jobs">All jobs</Link>
    <PageTitle title={job.title} eyebrow="Jobs" description={[job.department, job.location, displayLabel(job.work_arrangement)].filter(Boolean).join(' · ')}
      action={job.status === 'active' ? <Link className="button primary" to={`/jobs/${job.id}/invite`}>Invite candidates</Link> : undefined} />
    <div className="job-actions">
      <Link className="button secondary" to={`/jobs/${job.id}/compare`}>Compare candidates</Link>
      <span className="job-status" data-status={job.status}>{displayLabel(job.status)}</span>
      {['draft', 'active'].includes(job.status) && <Link className="button secondary" to={`/jobs/${job.id}/edit`}>Edit job</Link>}
      {statusActions[job.status].map(status => <button key={status} className="button secondary" disabled={state.isPending}
        onClick={() => { setNotice(''); state.mutate(status) }}>{actionNames[status]}</button>)}
    </div>
    {notice && <p role="status">{notice}</p>}
    {state.isError && <Failure title="Could not update job status">{state.error.message}{' '}
      <button className="button secondary" onClick={() => void cache.invalidateQueries({ queryKey: detailKey })}>Reload job</button></Failure>}
    <section className="panel form-panel job-section"><h2>Interview activity</h2>
      {stats.isPending ? <p role="status">Loading interview statistics…</p> : stats.isError ? <Failure title="Statistics unavailable">
        {stats.error.message} <button className="button secondary" onClick={() => void stats.refetch()}>Retry</button></Failure> :
        <dl className="job-stats">{Object.entries(stats.data).map(([key, value]) => <div key={key}><dt>{displayLabel(key)}</dt><dd>{value}</dd></div>)}</dl>}
    </section>
    <section className="panel form-panel job-section"><h2>Job and interview settings</h2>
      <p className="job-description">{job.description}</p>
      <dl className="job-fields">
        <div><dt>Employment type</dt><dd>{displayLabel(job.employment_type)}</dd></div>
        {job.experience_requirements && <div><dt>Experience requirements</dt><dd>{job.experience_requirements}</dd></div>}
        <div><dt>Technical skills</dt><dd>{job.required_skills.join(', ') || 'None specified'}</dd></div>
        <div><dt>Interview competencies</dt><dd>{job.competencies.join(', ')}</dd></div>
        <div><dt>Difficulty</dt><dd>{displayLabel(job.difficulty)}</dd></div>
        <div><dt>Duration</dt><dd>{job.duration_minutes} minutes</dd></div>
      </dl>
    </section>
    <JobReview id={job.id} />
  </>
}

export function JobEditor({ job }: { job?: Job }) {
  const { api } = useAuth()
  const cache = useQueryClient()
  const navigate = useNavigate()
  const [message, setMessage] = useState('')
  const [version, setVersion] = useState(job?.version)
  const [formJob, setFormJob] = useState(job)
  const save = useMutation({ mutationFn: async (form: FormData) => {
    const values = Object.fromEntries(form)
    const parsed = jobFields.safeParse({ ...values, duration_minutes: Number(values.duration_minutes),
      required_skills: splitLabels(String(values.required_skills)), competencies: splitLabels(String(values.competencies)) })
    if (!parsed.success) throw Error(parsed.error.issues.map(issue => `${displayLabel(String(issue.path[0]))} — ${issue.message}`).join(' '))
    return job && version ? api!.updateJob(job.id, { ...parsed.data, version }) : api!.createJob(parsed.data)
  }, onSuccess: updated => { cache.setQueryData(jobKey(updated.id), updated); void cache.invalidateQueries({ queryKey: jobsKey });
    void navigate(`/jobs/${updated.id}`, { state: { jobSaved: true } }) } })

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setMessage('')
    save.mutate(new FormData(event.currentTarget))
  }
  if (job && !['active', 'draft'].includes(job.status)) return <Failure title="This job is read-only"><Link to={`/jobs/${job.id}`}>Return to job</Link></Failure>
  return <>
    <PageTitle eyebrow="Jobs" title={job ? 'Edit job' : 'Create job'} description={job ? 'Updates apply to future invitations.' : 'New jobs are saved as drafts.'} />
    <section className="panel form-panel">
      {save.isError && <Failure title="Could not save job">{save.error.message}{' '}
        {job && save.error instanceof ApiError && save.error.status === 409 && <button type="button" className="button secondary"
          onClick={async () => { try { const updated = await api!.job(job.id); setFormJob(updated); setVersion(updated.version); save.reset()
            setMessage('Latest job loaded. Review it before saving.') } catch { setMessage('Unable to reload this job.') } }}>Reload latest job</button>}</Failure>}
      {message && <p role="status">{message}</p>}
      <form key={version ?? 'new'} onSubmit={submit}>
        <fieldset disabled={save.isPending}>
          <div className="job-fields">
            <Field label="Job title" name="title"><input id="title" name="title" defaultValue={formJob?.title} required maxLength={250} /></Field>
            <Field label="Department" name="department"><input id="department" name="department" defaultValue={formJob?.department} maxLength={120} /></Field>
            <Select label="Employment type" name="employment_type" options={employmentTypes} value={formJob?.employment_type} />
            <Select label="Work arrangement" name="work_arrangement" options={arrangements} value={formJob?.work_arrangement} />
            <Field label="Location" name="location"><input id="location" name="location" defaultValue={formJob?.location} maxLength={160} /></Field>
            <Field label="Experience requirements" name="experience_requirements"><input id="experience_requirements" name="experience_requirements" defaultValue={formJob?.experience_requirements} maxLength={500} /></Field>
          </div>
          <Field label="Job description" name="description"><textarea id="description" name="description" defaultValue={formJob?.description} rows={6} required maxLength={50000} /></Field>
          <div className="job-fields">
            <Field label="Required technical skills (one per line)" name="required_skills"><textarea id="required_skills" name="required_skills" rows={4} defaultValue={formJob?.required_skills.join('\n')} /></Field>
            <Field label="Interview competencies (one to five, one per line)" name="competencies"><textarea id="competencies" name="competencies" rows={4} required defaultValue={formJob?.competencies.join('\n')} /></Field>
            <Select label="Interview difficulty" name="difficulty" options={difficulties} value={formJob?.difficulty ?? 'intermediate'} />
            <Field label="Duration in minutes" name="duration_minutes"><input id="duration_minutes" name="duration_minutes" type="number" min={10} max={120} required defaultValue={formJob?.duration_minutes ?? 40} /></Field>
          </div>
          <div className="job-actions"><button className="button primary" type="submit">{save.isPending ? 'Saving…' : 'Save job'}</button>
            <Link className="button secondary" to={job ? `/jobs/${job.id}` : '/jobs'}>Cancel</Link></div>
        </fieldset>
      </form>
    </section>
  </>
}

function Field({ label, name, children }: { label: string; name: string; children: ReactNode }) {
  return <div className="field"><label htmlFor={name}>{label}</label>{children}</div>
}

function Select({ label, name, options, value }: { label: string; name: string; options: readonly string[]; value?: string }) {
  return <Field label={label} name={name}><select id={name} name={name} defaultValue={value ?? options[0]}>
    {options.map(option => <option key={option} value={option}>{displayLabel(option)}</option>)}</select></Field>
}
