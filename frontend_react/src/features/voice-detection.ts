export const SILENCE_MS = 10_000
export const PRE_ROLL_MS = 350
export const MIN_SPEECH_MS = 160

export type VoiceSignal = 'listening' | 'started' | 'speaking' | 'silence' | 'finished'

export class VoiceDetector {
  private floor = .001
  private onset = 0
  private quiet = 0
  private calibrationMs = 0
  started = false

  sample(rms: number, ms: number): { signal: VoiceSignal; silenceMs: number } {
    if (this.calibrationMs < MIN_SPEECH_MS) {
      this.floor = this.calibrationMs ? Math.min(this.floor, rms) : rms
      this.calibrationMs += ms
      return { signal: 'listening', silenceMs: 0 }
    }
    const speech = rms >= Math.max(.0028, this.floor * 2.6)
    if (!this.started) {
      this.onset = speech ? this.onset + ms : 0
      if (!speech) this.floor = this.floor * .96 + rms * .04
      if (this.onset >= MIN_SPEECH_MS) {
        this.started = true
        return { signal: 'started', silenceMs: 0 }
      }
      return { signal: 'listening', silenceMs: 0 }
    }
    this.quiet = speech ? 0 : this.quiet + ms
    return { signal: this.quiet >= SILENCE_MS ? 'finished' : this.quiet >= 300 ? 'silence' : 'speaking', silenceMs: this.quiet }
  }
}

export function rms(frame: Float32Array) {
  let mean = 0
  let power = 0
  for (const value of frame) { mean += value; power += value * value }
  return frame.length ? Math.sqrt(Math.max(0, power / frame.length - (mean / frame.length) ** 2)) : 0
}

export function pcmWave(frames: Float32Array[], sampleRate: number) {
  const samples = frames.reduce((sum, frame) => sum + frame.length, 0)
  const buffer = new ArrayBuffer(44 + samples * 2)
  const view = new DataView(buffer)
  const label = (offset: number, value: string) => [...value].forEach((char, index) => view.setUint8(offset + index, char.charCodeAt(0)))
  label(0, 'RIFF'); view.setUint32(4, 36 + samples * 2, true); label(8, 'WAVE'); label(12, 'fmt ')
  view.setUint32(16, 16, true); view.setUint16(20, 1, true); view.setUint16(22, 1, true)
  view.setUint32(24, sampleRate, true); view.setUint32(28, sampleRate * 2, true)
  view.setUint16(32, 2, true); view.setUint16(34, 16, true); label(36, 'data'); view.setUint32(40, samples * 2, true)
  let offset = 44
  for (const frame of frames) for (const value of frame) {
    view.setInt16(offset, Math.round(Math.max(-1, Math.min(1, value)) * 32767), true)
    offset += 2
  }
  return new Blob([buffer], { type: 'audio/wav' })
}
