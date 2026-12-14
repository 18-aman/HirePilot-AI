import { expect, it } from 'vitest'
import { comparison, distributionLabel } from './analytics'

it('labels the bounded score buckets and preserves a comparison with no selected attempt', () => {
  expect(distributionLabel('0')).toBe('0–<1')
  expect(distributionLabel('9')).toBe('9–10')
  const id = '33a97ebf-192d-494b-b6a2-de66f5986d50'
  const parsed = comparison.parse({ items: [{ id, candidate_id: id, name: 'Synthetic', decision: null, notes: [], attempt: null }], warnings: [] })
  expect(parsed.items[0].attempt).toBeNull()
})
