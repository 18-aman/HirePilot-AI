import { describe, expect, it } from 'vitest'
import { pcmWave, rms, VoiceDetector } from './voice-detection'
import { voiceTransition } from './voice-state'

describe('voice capture', () => {
  it('ignores calibrated background and a brief noise spike', () => {
    const detector = new VoiceDetector()
    for (let index = 0; index < 100; index++) expect(detector.sample(.012, 100).signal).toBe('listening')
    expect(detector.sample(.06, 100).signal).toBe('listening')
    expect(detector.sample(.012, 100).signal).toBe('listening')
    expect(detector.started).toBe(false)

    const quietRoom = new VoiceDetector()
    quietRoom.sample(.001, 200)
    expect(quietRoom.sample(.004, 200).signal).toBe('started')
  })

  it('requires ten uninterrupted seconds of silence after sustained speech', () => {
    const detector = new VoiceDetector()
    detector.sample(.004, 200)
    expect(detector.sample(.04, 80).signal).toBe('listening')
    expect(detector.sample(.04, 80).signal).toBe('started')
    expect(detector.sample(.004, 9_900).signal).toBe('silence')
    expect(detector.sample(.04, 100).silenceMs).toBe(0)
    expect(detector.sample(.004, 9_999).signal).toBe('silence')
    expect(detector.sample(.004, 1).signal).toBe('finished')
  })

  it('encodes audio in order and ignores a DC offset in its energy measurement', async () => {
    expect(rms(new Float32Array([.3, .3, .3]))).toBeCloseTo(0)
    const blob = pcmWave([new Float32Array([-.5]), new Float32Array([.5, 2])], 16_000)
    const result = new DataView(await blob.arrayBuffer())
    expect(blob.type).toBe('audio/wav')
    expect(result.getUint32(24, true)).toBe(16_000)
    expect(result.getUint32(40, true)).toBe(6)
    expect(result.getInt16(44, true)).toBeLessThan(0)
    expect(result.getInt16(48, true)).toBe(32_767)
  })

  it('only listens after speech and cannot answer twice in a turn', () => {
    expect(voiceTransition('INTERVIEWER_SPEAKING', 'onset')).toBe('INTERVIEWER_SPEAKING')
    expect(voiceTransition('INTERVIEWER_SPEAKING', 'spoken')).toBe('WAITING_FOR_SPEECH')
    expect(voiceTransition('WAITING_FOR_SPEECH', 'finish')).toBe('SUBMITTING')
    expect(voiceTransition('RECORDING_ANSWER', 'finish')).toBe('SUBMITTING')
    expect(voiceTransition('SUBMITTING', 'finish')).toBe('SUBMITTING')
    expect(voiceTransition('COMPLETED', 'recover')).toBe('COMPLETED')
  })
})
