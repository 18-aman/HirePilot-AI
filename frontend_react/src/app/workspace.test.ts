import { describe, expect, it } from 'vitest'
import { csvField, invitationLink, inviteFields } from '../features/invitations'
import { normalizeTurn, safeSourceUrl, scoringLabel } from '../features/reports'
import { filterSessions, summarize } from '../features/sessions'
import { expiresAt } from '../features/auth'
import type { SessionRow } from '../types/contracts'

const pending: SessionRow = {
  reference: 'report', session_id: 'secret', role_name: 'Software Engineer', email: 'candidate@example.test',
  status: 'PENDING', created_at: '2026-01-01T00:00:00Z', trust_score: 100, proctor_flags: [],
}

describe('recruiter data', () => {
  it('counts only persisted statuses and retains other statuses', () => {
    expect(summarize([pending, { ...pending, status: 'COMPLETED' }, { ...pending, status: 'INCOMPLETE' },
      { ...pending, status: 'IN_PROGRESS' }, { ...pending, status: 'UNKNOWN_STATE' }])).toEqual({
      total: 5, pending: 1, completed: 1, incomplete: 1, active: 1, other: [['UNKNOWN_STATE', 1]],
    })
  })

  it('filters by candidate or role and status', () => {
    expect(filterSessions([pending], 'ENGINEER', 'PENDING')).toEqual([pending])
    expect(filterSessions([pending], 'candidate', 'COMPLETED')).toEqual([])
  })

  it('keeps zero distinct from a historical missing score and unscored outcome', () => {
    expect(normalizeTurn({ question: 'Question', answer: 'Answer' }).rating).toBeUndefined()
    expect(normalizeTurn({ status: 'unscored', evaluation: { technical_correctness_rating: null } }).status).toBe('unscored')
    expect(normalizeTurn({ evaluation: { technical_correctness_rating: 0 } }).rating).toBe(0)
  })

  it('normalizes structured evaluator metadata and filters unsafe source links', () => {
    const turn = normalizeTurn({ evaluation: { evaluation_method: 'rubric-v2', evaluator_version: 'v2', criterion_assessments: [{}] } })
    expect(turn.version).toBe('v2')
    expect(turn.criteria).toHaveLength(1)
    expect(scoringLabel(turn.method)).toBe('Rubric scorer (experimental)')
    expect(safeSourceUrl('javascript:alert(1)')).toBeUndefined()
  })
})

describe('invitations and session contracts', () => {
  it('validates batch email addresses without accepting duplicates', () => {
    const data = { role_name: 'Engineer', job_description: 'Type-safe services' }
    expect(inviteFields.safeParse({ ...data, emails: 'a@example.test\nb@example.test' }).success).toBe(true)
    expect(inviteFields.safeParse({ ...data, emails: 'a@example.test, A@example.test' }).success).toBe(false)
    expect(inviteFields.safeParse({ ...data, emails: 'not-an-address' }).success).toBe(false)
  })

  it('encodes legacy links and escapes formula and quote content in CSV', () => {
    const url = invitationLink('id+&', 'https://hirepilot.example')
    expect(url).toBe('https://hirepilot.example/candidate.html?token=id%2B%26')
    expect(csvField('=SUM(1)')).toBe('"\'=SUM(1)"')
    expect(csvField('a"b,c')).toBe('"a""b,c"')
  })

  it('reads token expiry only for the client-side timeout', () => {
    expect(expiresAt('invalid')).toBeNull()
    expect(expiresAt('header.' + btoa(JSON.stringify({ exp: 42 })) + '.signature')).toBe(42_000)
  })
})
