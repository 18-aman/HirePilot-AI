import { describe, expect, it } from 'vitest'
import { jobFields, splitLabels, statusActions } from './jobs'

const fields = { title: 'Engineer', department: '', employment_type: 'full_time', experience_requirements: '',
  location: '', work_arrangement: 'remote', description: 'Build software.', required_skills: ['Python'],
  competencies: ['Testing'], difficulty: 'intermediate', duration_minutes: 40 }

describe('job form contract', () => {
  it('parses one label per line and rejects case-insensitive duplicates', () => {
    expect(splitLabels(' Python\r\n\n Testing ')).toEqual(['Python', 'Testing'])
    expect(jobFields.safeParse({ ...fields, competencies: ['Testing', 'testing'] }).success).toBe(false)
    expect(jobFields.safeParse(fields).success).toBe(true)
  })

  it('matches duration boundaries and exposes no transitions for archived jobs', () => {
    expect([9, 10, 120, 121].map(duration_minutes => jobFields.safeParse({ ...fields, duration_minutes }).success))
      .toEqual([false, true, true, false])
    expect(statusActions.archived).toEqual([])
    expect(statusActions.active).toEqual(['closed'])
  })
})
