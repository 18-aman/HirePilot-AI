import { describe, expect, it } from 'vitest'
import { CameraObservations, headPose } from './camera-landmarks'

describe('camera observations', () => {
  it('requires sustained multiple faces and resets on a clean or stale sample', () => {
    const checks = new CameraObservations()
    for (let now = 0; now < 4000; now += 500) expect(checks.sample(2, 'forward', now).multipleFaces).toBe(false)
    expect(checks.sample(2, 'forward', 4000).multipleFaces).toBe(true)
    expect(checks.sample(1, 'forward', 4500).multipleFaces).toBe(false)
    checks.sample(2, 'forward', 5000)
    expect(checks.sample(2, 'forward', 9200).multipleFaces).toBe(false)
  })

  it('warns on a sustained head turn without treating it as multiple faces', () => {
    const checks = new CameraObservations()
    expect(checks.sample(1, 'off-center', 0).lookForward).toBe(false)
    expect(checks.sample(1, 'off-center', 350).lookForward).toBe(false)
    expect(checks.sample(1, 'off-center', 700)).toMatchObject({ lookForward: true, multipleFaces: false, sustainedHeadTurn: false })
    expect(checks.sample(1, 'forward', 1050).lookForward).toBe(true)
    expect(checks.sample(1, 'forward', 1750).lookForward).toBe(true)
    expect(checks.sample(1, 'forward', 2500).lookForward).toBe(false)
  })

  it('distinguishes a moderate head turn from a small adjustment', () => {
    const matrix = (angle: number) => {
      const r = angle * Math.PI / 180
      return [Math.cos(r), 0, Math.sin(r), 0, 0, 1, 0, 0, -Math.sin(r), 0, Math.cos(r), 0, 0, 0, 0, 1]
    }
    const pitch = (angle: number) => {
      const r = angle * Math.PI / 180
      return [1, 0, 0, 0, 0, Math.cos(r), -Math.sin(r), 0, 0, Math.sin(r), Math.cos(r), 0, 0, 0, 0, 1]
    }
    expect(headPose(matrix(8))).toBe('forward')
    expect(headPose(matrix(-15))).toBe('off-center')
    expect(headPose(matrix(15))).toBe('off-center')
    expect(headPose(matrix(-30))).toBe('turned')
    expect(headPose(matrix(30))).toBe('turned')
    expect(headPose(pitch(-24))).toBe('turned')
    expect(headPose(pitch(24))).toBe('turned')
  })

  it('ends only after sustained clear turning and resets on a return, missing face, or stale frame', () => {
    const checks = new CameraObservations()
    for (let now = 0; now <= 9000; now += 500) {
      expect(checks.sample(1, 'off-center', now).sustainedHeadTurn).toBe(false)
    }
    for (let elapsed = 0; elapsed < 8000; elapsed += 500) {
      expect(checks.sample(1, 'turned', 10000 + elapsed)).toMatchObject({
        returnToScreen: elapsed >= 3000, sustainedHeadTurn: false,
      })
    }
    expect(checks.sample(1, 'turned', 18000).sustainedHeadTurn).toBe(true)
    expect(checks.sample(1, 'forward', 18500).returnToScreen).toBe(false)
    expect(checks.sample(0, 'turned', 19000).returnToScreen).toBe(false)
    expect(checks.sample(1, 'turned', 26000).sustainedHeadTurn).toBe(false)
  })
})
