import { useQueryClient } from '@tanstack/react-query'
import { zodResolver } from '@hookform/resolvers/zod'
import { ArrowLeft, Check, Copy, Download, MailPlus } from 'lucide-react'
import { useRef, useState } from 'react'
import { useForm } from 'react-hook-form'
import { Link } from 'react-router'
import type { z } from 'zod'

import { Failure, PageTitle } from '../components/ui'
import { useAuth } from '../features/auth'
import { csvField, invitationLink, inviteFields, splitEmails } from '../features/invitations'
import { sessionKey } from '../features/sessions'
import { jobKey } from '../features/jobs'
import type { Job } from '../features/jobs'
import { candidatesKey } from '../features/candidates'
import type { Candidate } from '../features/candidates'
import { ApiError } from '../services/api'
import type { Session } from '../types/contracts'

type Fields = z.infer<typeof inviteFields>
const replayWindowMs = 24 * 60 * 60 * 1000

function download(rows: Session[]) {
  const csv = ['Email,Interview_Link', ...rows.map((row) => [csvField(row.email ?? ''),
    csvField(invitationLink(row.session_id, window.location.origin))].join(','))].join('\r\n')
  const url = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' }))
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.download = 'interview_links.csv'
  anchor.click()
  window.setTimeout(() => URL.revokeObjectURL(url), 1000)
}

export function InvitePage({ job, candidate, repeat = false }: { job?: Job; candidate?: Candidate; repeat?: boolean } = {}) {
  const { api } = useAuth()
  const cache = useQueryClient()
  const submitting = useRef(false)
  const batchKey = useRef<string | null>(null)
  const submittedBatch = useRef<{ fields: Fields; startedAt: number } | null>(null)
  const [created, setCreated] = useState<Session[] | null>(null)
  const [missing, setMissing] = useState<string[]>([])
  const [error, setError] = useState('')
  const [uncertain, setUncertain] = useState(false)
  const [notice, setNotice] = useState('')
  const { register, handleSubmit, formState: { errors, isSubmitting }, reset } = useForm<Fields>({
    resolver: zodResolver(inviteFields), defaultValues: job ? { role_name: job.title, job_description: job.description, emails: candidate?.email ?? '' } : undefined,
  })

  async function submit(values: Fields) {
    if (submitting.current || !api || created !== null) return
    submitting.current = true
    setError('')
    setNotice('')
    const candidate_emails = splitEmails(values.emails)
    try {
      batchKey.current ??= crypto.randomUUID()
      submittedBatch.current ??= { fields: values, startedAt: Date.now() }
      const rows = job ? await api.inviteForJob(job.id, candidate ? { candidate_id: candidate.id, repeat } : { candidate_emails }, batchKey.current)
        : await api.invite({ role_name: values.role_name, job_description: values.job_description, candidate_emails }, batchKey.current)
      const returned = new Set(rows.map((row) => row.email?.toLowerCase()))
      setCreated(rows)
      setUncertain(false)
      setMissing(candidate_emails.filter((email) => !returned.has(email.toLowerCase())))
      void cache.invalidateQueries({ queryKey: sessionKey })
      if (job) void cache.invalidateQueries({ queryKey: [...jobKey(job.id), 'stats'] })
      if (job) void cache.invalidateQueries({ queryKey: candidatesKey })
    } catch (problem) {
      const unknown = !(problem instanceof ApiError) || problem.status === 0 || problem.status >= 500
        || (problem.status >= 200 && problem.status < 300) || problem.status === 408 || problem.status === 409
      setUncertain(unknown)
      if (!unknown) {
        batchKey.current = null
        submittedBatch.current = null
      }
      setError(problem instanceof Error ? problem.message : 'The invitation could not be confirmed.')
      if (unknown) void cache.invalidateQueries({ queryKey: sessionKey })
    } finally {
      submitting.current = false
    }
  }

  async function copy(row: Session) {
    try {
      await navigator.clipboard.writeText(invitationLink(row.session_id, window.location.origin))
      setNotice(`Link copied for ${row.email || 'the candidate'}.`)
    } catch {
      setNotice('Clipboard unavailable. Select the link below to copy it manually.')
    }
  }

  return <>
    <PageTitle eyebrow="Interviews" title={repeat ? 'Repeat interview invitation' : 'New invitation'}
      description={candidate ? `Invite ${candidate.full_name || candidate.email} for this job.` : 'Create technical interview links for one or more candidates.'}
      action={<Link to={job ? `/jobs/${job.id}` : '/interviews'} className="button secondary"><ArrowLeft size={16} aria-hidden="true" /> {job ? 'Return to job' : 'Interview history'}</Link>} />
    <div className="invite-grid">
      <section className="panel form-panel">
        <h2>Interview details</h2>
        <p className="muted">The role and job description guide the interview.</p>
        {error && <Failure title="Could not confirm invitations">{error}{uncertain && <>
          {' '}Review interview history before creating another batch. <Link to="/interviews">Open interview history</Link>
          {' '}<button type="button" className="button secondary" onClick={() => {
            const batch = submittedBatch.current
            if (batch && Date.now() - batch.startedAt < replayWindowMs) {
              void submit(batch.fields)
            } else {
              setError('The batch retry window has expired.')
            }
          }}>Retry same batch</button>
        </>}</Failure>}
        {created === null && <form noValidate onSubmit={handleSubmit(submit)}>
          <fieldset disabled={isSubmitting || uncertain}>
            <div className="field"><label htmlFor="role">Role title</label>
              <input id="role" readOnly={Boolean(job)} placeholder="e.g. Backend Engineer" {...register('role_name')}
                aria-invalid={Boolean(errors.role_name)} aria-describedby={errors.role_name ? 'role-error' : undefined} />
              {errors.role_name && <small id="role-error" className="field-error">{errors.role_name.message}</small>}
            </div>
            <div className="field"><label htmlFor="description">Job description</label>
              <textarea id="description" readOnly={Boolean(job)} rows={6} placeholder="Responsibilities, technical requirements, and role expectations"
                {...register('job_description')} aria-invalid={Boolean(errors.job_description)}
                aria-describedby={errors.job_description ? 'description-error' : undefined} />
              {errors.job_description && <small id="description-error" className="field-error">{errors.job_description.message}</small>}
            </div>
            <div className="field"><label htmlFor="candidate-emails">Candidate emails</label>
              <textarea id="candidate-emails" rows={3} readOnly={Boolean(candidate)} {...register('emails')} aria-invalid={Boolean(errors.emails)}
                aria-describedby={errors.emails ? 'candidate-error candidate-help' : 'candidate-help'} />
              <small id="candidate-help" className="muted">{candidate ? 'Uses the email from the selected candidate profile.' : 'Separate addresses with commas or new lines.'}</small>
              {errors.emails && <small id="candidate-error" className="field-error">{errors.emails.message}</small>}
            </div>
            <button className="button primary" type="submit"><MailPlus size={17} aria-hidden="true" />
              {isSubmitting ? 'Creating invitations...' : 'Create invitations'}
            </button>
          </fieldset>
        </form>}
        {created !== null && <div className="invite-results">
          <div className="alert info" role="status"><Check size={18} aria-hidden="true" />
            <span>{created.some(row => row.email_verification_required)
              ? `${created.length} ${created.length === 1 ? 'invitation created' : 'invitations created'}. Candidates open the private link from their inbox.`
              : `${created.length} ${created.length === 1 ? 'link returned' : 'links returned'}. Email delivery is unverified.`}</span>
          </div>
          {missing.length > 0 && <Failure title="Some invitations were unconfirmed">
            Review interview history before resending to {missing.join(', ')}.
          </Failure>}
          <ul>{created.map((row) => <li key={row.session_id}>
            {row.email_verification_required
              ? <strong>{row.email || 'Candidate email'}</strong>
              : <label htmlFor={`link-${row.session_id}`}>{row.email || 'Candidate link'}</label>}
            {row.email_status && <p className="muted">Email: {({
              queued: 'Queued',
              submitting: 'Submission in progress',
              provider_accepted: 'Accepted by email provider',
              delivery_unknown: 'Delivery unknown',
              delivery_failed: 'Submission failed',
            })[row.email_status]}</p>}
            {!row.email_verification_required && <div className="copy-row">
              <input readOnly id={`link-${row.session_id}`} value={invitationLink(row.session_id, window.location.origin)}
                onFocus={(event) => event.currentTarget.select()} />
              <button type="button" className="button secondary" onClick={() => void copy(row)}><Copy size={15} aria-hidden="true" /> Copy</button>
            </div>}
          </li>)}</ul>
          <p role="status" className="muted">{notice}</p>
          <div className="button-row">
            {created.some(row => !row.email_verification_required) && <button type="button" className="button secondary"
              onClick={() => download(created.filter(row => !row.email_verification_required))}><Download size={16} aria-hidden="true" /> Export CSV</button>}
            {missing.length ? <Link className="button secondary" to="/interviews">Review interview history</Link>
              : <button type="button" className="button secondary" onClick={() => {
                reset(); setCreated(null); setMissing([]); setNotice('')
                batchKey.current = null
                submittedBatch.current = null
              }}>Create another batch</button>}
          </div>
        </div>}
      </section>
      <aside className="panel invite-aside">
        <span className="heading-icon"><MailPlus size={20} aria-hidden="true" /></span>
        <h2>Candidate invitations</h2>
        <p>Each address receives its own interview link. You can copy or export created links for approved recipients.</p>
        <p>Unused links expire after 24 hours. Candidates use the existing interview portal.</p>
      </aside>
    </div>
  </>
}
