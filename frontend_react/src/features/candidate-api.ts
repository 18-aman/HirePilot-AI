import { z } from 'zod'

const timestamp = z.string().refine((value) => Number.isFinite(Date.parse(value)))
const clock = z.object({
  server_time: timestamp,
  expires_at: timestamp,
  remaining_seconds: z.number().int().nonnegative(),
})
const voicePolicy = z.object({ mode: z.enum(['proctored', 'accessible']), speech: z.enum(['local', 'server', 'fixture']),
  thinking_seconds: z.number().int().min(10).max(20), duration_minutes: z.number().positive(),
  max_answer_seconds: z.number().int().min(10).max(120), company: z.string() })
const invitation = z.discriminatedUnion('status', [
  z.object({ status: z.literal('ready'), role_name: z.string().optional(), email: z.string().optional(), voice: voicePolicy.optional() }),
  z.object({ status: z.literal('in_progress'), voice: voicePolicy.optional() }),
  z.object({ status: z.literal('terminated'), reason: z.string().optional() }),
])
const ready = z.object({ status: z.literal('ready') })
const terminal = z.object({
  status: z.literal('terminated'), reason: z.string().optional(), message: z.string(),
  answered_turn_id: z.string().optional(),
})
const question = clock.extend({
  status: z.literal('success'), turn_id: z.string().min(1), question: z.string(), audio_url: z.string(),
  pending_submission: z.boolean(), proctor_consent: z.boolean(),
  completed_turns: z.array(z.object({ turn_id: z.string(), question: z.string(), answer: z.string() })),
  answered_turn_id: z.string().optional(), transcript: z.string().optional(),
})
const lifecycle = z.discriminatedUnion('status', [ready, question, terminal])
const receipt = z.discriminatedUnion('status', [question, terminal])

export type Clock = z.infer<typeof clock>
export type Question = z.infer<typeof question>
export type Lifecycle = z.infer<typeof lifecycle>
export type Invitation = Extract<z.infer<typeof invitation>, { status: 'ready' }>
export type VoicePolicy = z.infer<typeof voicePolicy>
export type Answer = { kind: 'text'; text: string } | { kind: 'audio'; blob: Blob; filename: string } | { kind: 'no-speech' }

export class CandidateError extends Error {
  constructor(readonly status: number, message: string, readonly timing?: Clock, readonly retryAfter?: number) {
    super(message)
  }
}

export function deadlineFromServer(value: Clock, now = performance.now()) {
  const duration = Date.parse(value.expires_at) - Date.parse(value.server_time)
  return now + Math.max(0, Math.min(duration, value.remaining_seconds * 1000))
}

async function candidateRequest(path: string, signal?: AbortSignal, body?: FormData | object, proof?: string) {
  const timeout = AbortSignal.timeout(30_000)
  const multipart = body instanceof FormData
  let response: Response
  try {
    response = await fetch('/api' + path, {
      method: body ? 'POST' : 'GET',
      signal: signal ? AbortSignal.any([signal, timeout]) : timeout,
      credentials: 'omit', cache: 'no-store', redirect: 'error', referrerPolicy: 'no-referrer',
      headers: {
        ...(body && !multipart ? { 'Content-Type': 'application/json' } : {}),
        ...(proof ? { 'X-HirePilot-Email-Proof': proof } : {}),
      },
      body: multipart ? body : body ? JSON.stringify(body) : undefined,
    })
  } catch {
    throw new CandidateError(0, 'Could not reach the interview service. Check your connection and try again.')
  }
  if (response.ok) return response
  const payload: unknown = await response.json().catch(() => null)
  const failure = z.object({ detail: z.unknown() }).safeParse(payload)
  const detail = failure.success ? failure.data.detail : null
  const early = clock.extend({ code: z.literal('deadline_not_reached') }).safeParse(detail)
  const retryAfter = Number(response.headers.get('Retry-After'))
  throw new CandidateError(response.status, typeof detail === 'string' ? detail : 'The interview service could not complete the request.',
    early.success ? early.data : undefined, retryAfter > 0 ? retryAfter : undefined)
}

export function candidateApi(session_id: string, proof?: string) {
  const request = (path: string, signal?: AbortSignal, body?: FormData | object) =>
    candidateRequest(path, signal, body, proof)
  async function decode<T>(schema: z.ZodType<T>, path: string, signal?: AbortSignal, body?: FormData | object) {
    const response = await request(path, signal, body)
    const data = schema.safeParse(await response.json().catch(() => null))
    if (!data.success) throw new CandidateError(0, 'The interview service returned an unreadable response. Check your interview status.')
    return data.data
  }
  const session = '/session/' + encodeURIComponent(session_id)
  return {
    invitation: (signal?: AbortSignal) => decode(invitation, session, signal),
    resume: (signal?: AbortSignal) => decode(lifecycle, session + '/resume', signal),
    start: (profile: { name: string; email: string; resume_text: string; proctor_consent: boolean }) =>
      decode(receipt, '/interview/start', undefined, { session_id, ...profile }),
    pdf: (file: File) => {
      const form = new FormData()
      form.set('file', file)
      form.set('session_id', session_id)
      return decode(z.object({ text: z.string().min(1) }), '/interview/parse-resume', undefined, form)
    },
    answer: (turn_id: string, answer: Answer) => {
      if (answer.kind === 'no-speech') return decode(receipt, '/interview/answer/no-speech', undefined, { session_id, turn_id })
      if (answer.kind === 'text') return decode(receipt, '/interview/answer', undefined, {
        session_id, turn_id, answer_text: answer.text,
      })
      const form = new FormData()
      form.set('session_id', session_id)
      form.set('turn_id', turn_id)
      form.set('audio', answer.blob, answer.filename)
      return decode(receipt, '/interview/answer/audio', undefined, form)
    },
    pending: (turn_id: string) => decode(receipt, '/interview/resume-pending', undefined, { session_id, turn_id }),
    event: (event: 'timeout' | 'termination' | 'tab_switch' | 'left_fullscreen' | 'multiple_faces_client' | 'head_turned_client') =>
      decode(terminal, '/interview/event', undefined, { session_id, event }),
    stopMonitoring: () => request('/interview/monitoring/stop', undefined, { session_id }),
    frame: (image_data: string, signal: AbortSignal, local_face_absent = false) => decode(
      z.union([terminal, z.object({ status: z.enum(['success', 'ignored']), observations: z.array(z.string()).optional(),
        camera_missing_seconds: z.number().nonnegative().optional() })]),
      '/interview/proctor/frame', signal, { session_id, image_data, local_face_absent }),
    audio: async (turn: Question, signal: AbortSignal) => {
      const expected = session + '/audio/' + encodeURIComponent(turn.turn_id)
      if (turn.audio_url !== expected) throw new CandidateError(0, 'Question audio is unavailable.')
      const response = await request(expected, signal)
      if (!response.headers.get('Content-Type')?.startsWith('audio/mpeg')) throw new CandidateError(0, 'Question audio is unavailable.')
      return response.blob()
    },
  }
}

export type CandidateApi = ReturnType<typeof candidateApi>
