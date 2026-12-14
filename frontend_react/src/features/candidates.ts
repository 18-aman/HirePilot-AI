import { z } from 'zod'

export const sources = ['recruiter', 'direct', 'referral', 'job_board', 'other'] as const
export const decisions = ['under_review', 'shortlisted', 'rejected', 'withdrawn'] as const
export type Decision = typeof decisions[number]
export const transitions: Record<Decision | 'new', readonly Decision[]> = {
  new: ['under_review', 'rejected', 'withdrawn'], under_review: ['shortlisted', 'rejected', 'withdrawn'],
  shortlisted: ['under_review', 'rejected', 'withdrawn'], rejected: ['under_review'], withdrawn: [],
}
export const profileFields = z.object({ full_name: z.string().trim().min(1).max(200), email: z.string().trim().max(254)
  .refine(value => /^[^\s@,;<>]+@[^\s@,;<>]+\.[^\s@,;<>]+$/.test(value), 'Enter a valid email address.'),
  phone: z.string().trim().max(40).regex(/^[0-9+(). -]*$/), current_role: z.string().trim().max(200),
  experience: z.string().trim().max(4000), education: z.string().trim().max(4000),
  technical_skills: z.array(z.string().trim().min(1).max(120)).max(30)
    .refine(items => new Set(items.map(item => item.toLowerCase())).size === items.length, 'Use distinct skills.'),
})
export type ProfileFields = z.infer<typeof profileFields>
const summary = z.object({ id: z.uuid(), full_name: z.string(), email: z.string(), current_role: z.string(), archived: z.boolean() })
export const candidatePage = z.object({ items: z.array(summary), total: z.number().int() })
export const candidate = summary.extend({ phone: z.string(), experience: z.string(), education: z.string(),
  technical_skills: z.array(z.string()), version: z.number().int(), created_at: z.string(), updated_at: z.string() })
export const application = z.object({ id: z.uuid(), job_id: z.uuid(), title: z.string(), job_status: z.string(), source: z.string(),
  applied_at: z.string(), decision: z.enum(decisions).nullable(), version: z.number().int(), progress: z.string(),
  interviews: z.array(z.object({ reference: z.string().regex(/^[a-f0-9]{64}$/), status: z.string(), created_at: z.string() })),
  history: z.array(z.object({ kind: z.string(), status: z.string(), occurred_at: z.string(), reason: z.string().nullable().optional() })),
})
export type Candidate = z.infer<typeof candidate>
export type Application = z.infer<typeof application>
export const candidatesKey = ['candidates'] as const
export const candidateKey = (id: string) => [...candidatesKey, 'detail', id] as const
