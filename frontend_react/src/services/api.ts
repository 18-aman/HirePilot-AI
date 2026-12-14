import type { ZodType } from 'zod'
import { sessions, token } from '../types/contracts'
import type { Credentials, InviteRequest } from '../types/contracts'
import { job, jobPage, jobStats } from '../features/jobs'
import type { JobFields, JobStatus } from '../features/jobs'
import { application, candidate, candidatePage } from '../features/candidates'
import type { Decision, ProfileFields } from '../features/candidates'
import { z } from 'zod'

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
  sessions: (signal?: AbortSignal) => request('/recruiter/sessions', sessions, { token, expired, signal }),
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
  setDecision: (id: string, applicationId: string, status: Decision, version: number) =>
    request(candidatePath(id) + '/applications/' + encodeURIComponent(applicationId) + '/status', application,
      { token, expired, body: { status, version } }),
})

function jobPath(id: string) { return '/recruiter/jobs/' + encodeURIComponent(id) }
function candidatePath(id: string) { return '/recruiter/candidates/' + encodeURIComponent(id) }
