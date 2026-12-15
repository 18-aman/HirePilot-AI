import { z } from 'zod'

// Mirrors backend/schemas.py; transcript entries deliberately support legacy records.
export const session = z.object({
  session_id: z.string(),
  role_name: z.string().nullish(),
  job_description: z.string().nullish(),
  name: z.string().nullish(),
  email: z.string().nullish(),
  status: z.string(),
  created_at: z.string(),
  final_score: z.string().nullish(),
  transcript: z.array(z.record(z.string(), z.unknown())).nullish(),
  trust_score: z.number().nullable(),
  proctor_flags: z.array(z.string()).nullable(),
  email_status: z.enum(["queued", "submitting", "provider_accepted", "delivery_unknown", "delivery_failed"]).optional(),
  email_verification_required: z.boolean().optional(),
})
export const sessions = z.array(session)
export const interviewSummary = session.pick({ role_name: true, name: true, email: true, status: true,
  created_at: true, final_score: true }).extend({ reference: z.string().regex(/^[a-f0-9]{64}$/) })
export const interviewReport = interviewSummary.extend(session.pick({ transcript: true, trust_score: true, proctor_flags: true }).shape)
export const credentials = z.object({
  email: z.string().trim().email('Enter a valid email address.'),
  password: z.string().min(1, 'Enter your password.'),
})
export const token = z.object({ access_token: z.string().min(1), token_type: z.literal('bearer') })
export type Session = z.infer<typeof session>
export type SessionRow = z.infer<typeof interviewSummary>
export type Credentials = z.infer<typeof credentials>
export type InviteRequest = { role_name: string; job_description: string; candidate_emails: string[] }
