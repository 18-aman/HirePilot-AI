import { z } from 'zod'

const count = z.number().int().nonnegative()
const report = z.string().regex(/^[a-f0-9]{64}$/)
const bins = z.record(z.string(), count)
export const dashboard = z.object({ start: z.string(), end: z.string(), more_jobs: z.boolean(),
  metrics: z.object({ total_jobs: count, active_jobs: count, candidates: count, applications: count, invitations: count,
    initialized: count, completed: count, completed_with_start: count, terminal_missing_start: count, completion_rate: z.number().nullable() }),
  stages: bins, jobs: z.array(z.object({ id: z.uuid(), title: z.string(), status: z.string(), applications: count,
    candidates: count, shortlisted: count, invitations: count, initialized: count, completed: count })),
  trend: z.array(z.object({ day: z.string(), completed: count })), activity: z.array(z.object({ candidate_id: z.uuid(),
    application_id: z.uuid().nullable(), job_id: z.uuid().nullable(), event: z.string(), occurred_at: z.string() })),
})
export const assessmentAnalytics = z.object({ coverage: bins, more_groups: z.boolean(),
  methods: z.array(z.object({ method: z.string(), version: z.string(), turns: count })),
  groups: z.array(z.object({ job_id: z.uuid().nullable(), title: z.string(), job_version: count.nullable(),
    evaluation: z.string(), configuration_group: z.string(), outcome: z.string(), sessions: count, overall: bins,
    competencies: z.array(z.object({ name: z.string(), method: z.string(), version: z.string(), bins })) })),
})
export const options = z.object({ items: z.array(z.object({ id: z.uuid(), candidate_id: z.uuid(), name: z.string() })), more: z.boolean() })
export const attempts = z.object({ items: z.array(z.object({ reference: report, status: z.string(), created_at: z.string() })), more: z.boolean() })
const configuration = z.object({ competencies: z.array(z.string()).optional(), required_skills: z.array(z.string()).optional(),
  difficulty: z.string().optional(), duration_minutes: z.number().optional() }).nullable()
export const comparison = z.object({ warnings: z.array(z.string()), items: z.array(z.object({ id: z.uuid(), candidate_id: z.uuid(),
  name: z.string(), decision: z.string().nullable(), notes: z.array(z.object({ body: z.string(), created_at: z.string(), application_specific: z.boolean() })),
  attempt: z.object({ reference: report, status: z.string(), created_at: z.string(), issued_role: z.string(), score: z.number().nullable(),
    configuration, job_version: count.nullable(), methods: z.array(z.tuple([z.string(), z.string()])), strategy: z.string(),
    weights: z.record(z.string(), z.array(z.tuple([z.string(), z.number()]))), competencies: z.record(z.string(), z.number()),
    evidence: z.array(z.object({ competency: z.string().nullable(), question: z.string(), answer: z.string(), feedback: z.string(),
      criterion_evidence: z.array(z.string()), status: z.string(), score: z.number().nullable() })), more_evidence: z.boolean() }).nullable() })) })
export type ComparisonItem = z.infer<typeof comparison>['items'][number]
export type Selection = { application_id: string; reference: string | null }

export function distributionLabel(bin: string) {
  return bin === '9' ? '9–10' : `${bin}–<${Number(bin) + 1}`
}
