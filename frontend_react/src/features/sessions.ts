import { useQuery } from '@tanstack/react-query'
import { useAuth } from './auth'
import type { SessionRow } from '../types/contracts'

const STATUS: Record<string, string> = {
  PENDING: 'Pending', IN_PROGRESS: 'In progress', COMPLETED: 'Completed', INCOMPLETE: 'Incomplete',
}

export const statusLabel = (status: string) => STATUS[status] ?? status.replaceAll('_', ' ').toLowerCase()
export const sessionKey = ['recruiter', 'sessions'] as const

export function useSessions() {
  const { api } = useAuth()
  return useQuery({
    queryKey: sessionKey,
    queryFn: async ({ signal }) => {
      if (!api) throw new Error('Sign in to view interview sessions.')
      return api.interviewSummaries(signal)
    },
    enabled: Boolean(api),
  })
}

export function summarize(items: Pick<SessionRow, 'status'>[]) {
  const counts = new Map<string, number>()
  for (const session of items) counts.set(session.status, (counts.get(session.status) ?? 0) + 1)
  return {
    total: items.length,
    active: counts.get('IN_PROGRESS') ?? 0,
    completed: counts.get('COMPLETED') ?? 0,
    pending: counts.get('PENDING') ?? 0,
    incomplete: counts.get('INCOMPLETE') ?? 0,
    other: Array.from(counts.entries()).filter(([status]) => !Object.hasOwn(STATUS, status)),
  }
}

export function filterSessions(items: SessionRow[], filter: string, status: string) {
  const query = filter.trim().toLowerCase()
  return items.filter((session) => (
    (!status || session.status === status)
    && [session.name, session.email, session.role_name].some((value) => (value ?? '').toLowerCase().includes(query))
  ))
}

const dateTime = new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' })
export function formatDate(value: string) {
  // Session timestamps are server UTC, including older timezone-less records.
  const ms = Date.parse(/(?:Z|[+-]\d{2}:\d{2})$/i.test(value) ? value : value + 'Z')
  return Number.isFinite(ms) ? dateTime.format(ms) : 'Unavailable'
}

export const recentFirst = <T extends Pick<SessionRow, 'created_at'>>(items: T[]) =>
  [...items].sort((a, b) => Date.parse(b.created_at) - Date.parse(a.created_at))
