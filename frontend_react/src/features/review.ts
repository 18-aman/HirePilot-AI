import { z } from 'zod'

export const colors = ['slate', 'blue', 'green', 'purple', 'amber'] as const
export const tag = z.object({ id: z.uuid(), name: z.string(), color: z.enum(colors).nullable(), archived: z.boolean(), version: z.number() })
export const note = z.object({ id: z.uuid(), application_id: z.uuid().nullable(), author_id: z.string(), body: z.string(),
  archived: z.boolean(), version: z.number(), created_at: z.string(), updated_at: z.string() })
export const activity = z.object({ more: z.boolean(), items: z.array(z.object({ event: z.string(), occurred_at: z.string(),
  application_id: z.uuid().nullable(), detail: z.string().nullable(), actor_id: z.string().nullable() })) })
export const jobReview = z.object({ more: z.boolean(), items: z.array(z.object({ application_id: z.uuid(), candidate_id: z.uuid(),
  full_name: z.string(), email: z.string(), decision: z.string().nullable(), report_reference: z.string().nullable() })) })
export type Tag = z.infer<typeof tag>
export type Note = z.infer<typeof note>
