import { z } from 'zod'

export const jobStatus = z.enum(['draft', 'active', 'closed', 'archived'])
export const employmentTypes = ['full_time', 'part_time', 'contract', 'internship', 'temporary'] as const
export const arrangements = ['onsite', 'hybrid', 'remote'] as const
export const difficulties = ['foundational', 'intermediate', 'advanced'] as const
const labels = (min: number, max: number) => z.array(z.string().trim().min(1).max(120)).min(min).max(max)
  .refine(values => new Set(values.map(value => value.toLowerCase())).size === values.length, 'Use distinct entries.')

export const jobFields = z.object({
  title: z.string().trim().min(1).max(250), department: z.string().trim().max(120),
  employment_type: z.enum(employmentTypes), experience_requirements: z.string().trim().max(500),
  location: z.string().trim().max(160), work_arrangement: z.enum(arrangements),
  description: z.string().trim().min(1).max(50000), required_skills: labels(0, 30),
  competencies: labels(1, 5), difficulty: z.enum(difficulties), duration_minutes: z.number().int().min(10).max(120),
})
export const job = jobFields.extend({ id: z.uuid(), status: jobStatus, version: z.number().int(),
  created_at: z.string(), updated_at: z.string() })
export const jobPage = z.object({ items: z.array(job), total: z.number().int() })
export const jobStats = z.object({ invited: z.number(), pending: z.number(), in_progress: z.number(),
  completed: z.number(), other: z.number() })
export type Job = z.infer<typeof job>
export type JobFields = z.infer<typeof jobFields>
export type JobStatus = z.infer<typeof jobStatus>
export const jobsKey = ['jobs'] as const
export const jobKey = (id: string) => [...jobsKey, 'detail', id] as const
export const statusActions: Record<JobStatus, readonly JobStatus[]> = {
  draft: ['active', 'archived'], active: ['closed'], closed: ['archived'], archived: [],
}

export function displayLabel(value: string) {
  return value.replaceAll('_', ' ').replace(/^./, letter => letter.toUpperCase())
}

export function splitLabels(text: string) {
  return text.split(/\r?\n/).map(label => label.trim()).filter(Boolean)
}
