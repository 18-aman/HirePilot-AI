import { expect, it } from 'vitest'
import { application, profileFields, transitions } from './candidates'

it('checks profile fields and keeps recruitment transitions separate from interview progress', () => {
  const profile = { full_name: 'Example', email: 'example@example.test', phone: '', current_role: '',
    experience: '', education: '', technical_skills: ['Python'] }
  expect(profileFields.safeParse(profile).success).toBe(true)
  expect(profileFields.safeParse({ ...profile, technical_skills: ['Python', 'python'] }).success).toBe(false)
  expect(transitions.new).not.toContain('shortlisted')
  expect(transitions.rejected).toEqual(['under_review'])
  const reference = application.shape.interviews.element.shape.reference
  expect(reference.safeParse('synthetic-token').success).toBe(false)
  expect(reference.safeParse('a'.repeat(64)).success).toBe(true)
})
