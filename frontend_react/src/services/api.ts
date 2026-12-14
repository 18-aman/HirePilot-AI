import type { ZodType } from 'zod'
import { interviewReport, interviewSummary, sessions, token } from '../types/contracts'
import type { Credentials, InviteRequest } from '../types/contracts'
import { job, jobPage, jobStats } from '../features/jobs'
import type { JobFields, JobStatus } from '../features/jobs'
import { application, candidate, candidatePage } from '../features/candidates'
import type { Decision, ProfileFields } from '../features/candidates'
import { z } from 'zod'
import { activity, jobReview, note, tag } from '../features/review'
import type { Tag } from '../features/review'
import { assessmentAnalytics, attempts, comparison, dashboard, options } from '../features/analytics'
import type { Selection } from '../features/analytics'

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message)
    this.name = 'ApiError'
  }
}

function responseError(status: number, body: unknown) {
  if (status === 403) return 'You do not have access to this workspace resource.'
  if (status >= 500) return 'The server could not complete the request. Try again shortly.'
  if (typeof body === 'object' && body && 'detail' in body && typeof body.detail === 'string') {
    return body.detail
  }
  if (status === 422) return 'Check the information you entered and try again.'
  return 'The request could not be completed.'
}

async function request<T>(path: string, schema: ZodType<T>, options: {
  body?: unknown
  token?: string
  signal?: AbortSignal
  expired?: () => void
  idempotencyKey?: string
  method?: 'PUT'
} = {}): Promise<T> {
  const headers = new Headers({ Accept: 'application/json' })
  if (options.idempotencyKey) headers.set("Idempotency-Key", options.idempotencyKey)
  if (options.token) headers.set('Authorization', `Bearer ${options.token}`)
  if (options.body !== undefined) headers.set('Content-Type', 'application/json')
  let response: Response
  try {
    response = await fetch('/api' + path, {
      method: options.method ?? (options.body === undefined ? 'GET' : 'POST'),
      body: options.body === undefined ? undefined : JSON.stringify(options.body),
      headers,
      cache: 'no-store',
      signal: options.signal,
      redirect: 'error',
    })
  } catch (error) {
    if (options.signal?.aborted) throw error
    throw new ApiError(0, 'Could not reach HirePilot. Check your connection and try again.')
  }
  const body: unknown = await response.json().catch(() => null)
  if (!response.ok) {
    if (response.status === 401) options.expired?.()
    throw new ApiError(response.status, responseError(response.status, body))
  }
  const result = schema.safeParse(body)
  if (!result.success) throw new ApiError(response.status, 'HirePilot returned an unexpected response.')
  return result.data
}

export const authenticate = (mode: 'login' | 'register', body: Credentials, signal?: AbortSignal) =>
  request('/auth/' + mode, token, { body, signal })

export const recruiterApi = (token: string, expired: () => void) => ({
  analytics: (query: URLSearchParams, signal?: AbortSignal) =>
    request('/recruiter/analytics?' + query, dashboard, { token, expired, signal }),
  assessments: (query: URLSearchParams, signal?: AbortSignal) =>
    request('/recruiter/analytics/assessments?' + query, assessmentAnalytics, { token, expired, signal }),
  comparisonOptions: (job: string, offset: number, signal?: AbortSignal) =>
    request(jobPath(job) + '/comparison-options?offset=' + offset, options, { token, expired, signal }),
  comparisonAttempts: (job: string, application: string, offset: number, signal?: AbortSignal) =>
    request(jobPath(job) + '/comparison-options/' + encodeURIComponent(application) + '/attempts?offset=' + offset,
      attempts, { token, expired, signal }),
  compare: (job: string, selections: Selection[]) =>
    request(jobPath(job) + '/comparison', comparison, { token, expired, body: { selections } }),
  interviewSummaries: (signal?: AbortSignal) => request('/recruiter/interviews/summaries', z.array(interviewSummary), { token, expired, signal }),
  interviewReport: (reference: string, signal?: AbortSignal) =>
    request('/recruiter/interviews/reports/' + encodeURIComponent(reference), interviewReport, { token, expired, signal }),
  invite: (body: InviteRequest, idempotencyKey: string) =>
    request('/recruiter/sessions', sessions, { token, expired, body, idempotencyKey }),
  jobs: (query: URLSearchParams, signal?: AbortSignal) =>
    request('/recruiter/jobs?' + query, jobPage, { token, expired, signal }),
  job: (id: string, signal?: AbortSignal) => request(jobPath(id), job, { token, expired, signal }),
  jobStats: (id: string, signal?: AbortSignal) => request(jobPath(id) + '/stats', jobStats, { token, expired, signal }),
  createJob: (body: JobFields) => request('/recruiter/jobs', job, { token, expired, body }),
  updateJob: (id: string, body: JobFields & { version: number }) =>
    request(jobPath(id), job, { token, expired, body, method: 'PUT' }),
  changeJobStatus: (id: string, status: JobStatus, version: number) =>
    request(jobPath(id) + '/status', job, { token, expired, body: { status, version } }),
  inviteForJob: (id: string, body: { candidate_emails: string[] } | { candidate_id: string; repeat: boolean }, idempotencyKey: string) =>
    request(jobPath(id) + '/invitations', sessions, { token, expired, body, idempotencyKey }),
  candidates: (query: URLSearchParams, signal?: AbortSignal) =>
    request('/recruiter/candidates?' + query, candidatePage, { token, expired, signal }),
  candidate: (id: string, signal?: AbortSignal) => request(candidatePath(id), candidate, { token, expired, signal }),
  createCandidate: (body: ProfileFields) => request('/recruiter/candidates', candidate, { token, expired, body }),
  editCandidate: (id: string, body: ProfileFields & { version: number }) =>
    request(candidatePath(id), candidate, { token, expired, body, method: 'PUT' }),
  archiveCandidate: (id: string, version: number) =>
    request(candidatePath(id) + '/archive', candidate, { token, expired, body: { version } }),
  applications: (id: string, signal?: AbortSignal) =>
    request(candidatePath(id) + '/applications', z.array(application), { token, expired, signal }),
  linkApplication: (id: string, job_id: string, source: string) =>
    request(candidatePath(id) + '/applications', application, { token, expired, body: { job_id, source } }),
  setDecision: (id: string, applicationId: string, status: Decision, version: number, reason?: string) =>
    request(candidatePath(id) + '/applications/' + encodeURIComponent(applicationId) + '/status', application,
      { token, expired, body: { status, version, reason } }),
  notes: (id: string, signal?: AbortSignal) => request(candidatePath(id) + '/notes', z.array(note), { token, expired, signal }),
  addNote: (id: string, body: string, application_id: string | null) =>
    request(candidatePath(id) + '/notes', note, { token, expired, body: { body, application_id } }),
  editNote: (id: string, noteId: string, body: string, version: number) =>
    request(candidatePath(id) + '/notes/' + noteId, note, { token, expired, body: { body, version }, method: 'PUT' }),
  archiveNote: (id: string, noteId: string, version: number) =>
    request(candidatePath(id) + '/notes/' + noteId + '/archive', note, { token, expired, body: { version } }),
  tags: (signal?: AbortSignal) => request('/recruiter/tags', z.array(tag), { token, expired, signal }),
  assignedTags: (id: string, signal?: AbortSignal) => request(candidatePath(id) + '/tags', z.array(z.uuid()), { token, expired, signal }),
  addTag: (name: string, color: Tag['color']) => request('/recruiter/tags', tag, { token, expired, body: { name, color } }),
  editTag: (id: string, name: string, color: Tag['color'], version: number) =>
    request('/recruiter/tags/' + id, tag, { token, expired, method: 'PUT', body: { name, color, version } }),
  archiveTag: (id: string, version: number) => request('/recruiter/tags/' + id + '/archive', tag, { token, expired, body: { version } }),
  assignTag: (id: string, tagId: string, assigned: boolean) => request(candidatePath(id) + '/tags/' + tagId,
    z.object({ assigned: z.boolean() }), { token, expired, method: 'PUT', body: { assigned } }),
  activity: (id: string, offset: number, signal?: AbortSignal) =>
    request(candidatePath(id) + '/activity?limit=20&offset=' + offset, activity, { token, expired, signal }),
  jobReview: (id: string, shortlisted: boolean, offset: number, signal?: AbortSignal) =>
    request(jobPath(id) + `/review?shortlisted=${shortlisted}&offset=${offset}`, jobReview, { token, expired, signal }),
})

function jobPath(id: string) { return '/recruiter/jobs/' + encodeURIComponent(id) }
function candidatePath(id: string) { return '/recruiter/candidates/' + encodeURIComponent(id) }
