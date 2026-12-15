import { useEffect, useRef, useState } from 'react'
import type { Answer, CandidateApi, Question, VoicePolicy } from './candidate-api'
import { live, tone } from './voice-devices'
import type { Devices } from './voice-devices'
import { MIN_SPEECH_MS, pcmWave, PRE_ROLL_MS, rms, SILENCE_MS, VoiceDetector } from './voice-detection'
import { voiceTransition } from './voice-state'
import type { VoiceEvent, VoicePhase } from './voice-state'
import processorUrl from './voice-processor.js?url'

export function speakLocal(text: string, volume: number, done: (ok: boolean) => void) {
  const synth = window.speechSynthesis
  if (!synth || typeof SpeechSynthesisUtterance !== 'function') { done(false); return undefined }
  let phrase: SpeechSynthesisUtterance | undefined
  const timer = window.setTimeout(() => { if (!start()) done(false) }, 1000)
  function stopWaiting() {
    window.clearTimeout(timer)
    synth.removeEventListener('voiceschanged', start)
  }
  function start() {
    const voice = synth.getVoices().find(item => item.localService && /^en(?:-|$)/i.test(item.lang))
    if (!voice) return false
    stopWaiting()
    phrase = new SpeechSynthesisUtterance(text)
    phrase.voice = voice; phrase.lang = voice.lang; phrase.volume = volume
    phrase.onend = () => done(true); phrase.onerror = () => done(false)
    synth.speak(phrase)
    return true
  }
  if (!start()) synth.addEventListener('voiceschanged', start)
  return () => {
    stopWaiting()
    if (phrase) { phrase.onend = phrase.onerror = null; synth.cancel() }
  }
}

const labels: Record<VoicePhase, string> = {
  DEVICE_CHECK: 'Check your devices', READY: 'Ready to start', INTERVIEWER_SPEAKING: 'Interviewer speaking',
  WAITING_FOR_SPEECH: 'Listening · speak when ready', RECORDING_ANSWER: 'Recording your answer',
  SILENCE_DETECTED: 'Pause detected', SUBMITTING: 'Submitting · transcribing and evaluating', QUESTION_LOADING: 'Loading the next question',
  COMPLETED: 'Interview completed', RECOVERY: 'Getting your question ready', ERROR: 'Voice needs attention',
}

const processors = new WeakMap<AudioContext, Promise<void>>()

function loadProcessor(context: AudioContext) {
  let processor = processors.get(context)
  if (!processor) {
    processor = context.audioWorklet.addModule(processorUrl).catch(error => {
      processors.delete(context)
      throw error
    })
    processors.set(context, processor)
  }
  return processor
}

export function VoiceInterview({ api, turn, policy, devices, disabled, takeWelcome, onAnswer, onDeviceLoss }: {
  api: CandidateApi; turn: Question; policy: VoicePolicy; devices: Devices; disabled: boolean;
  takeWelcome: (turnID: string) => boolean; onAnswer: (answer: Answer) => void; onDeviceLoss: () => void
}) {
  const [phase, setPhase] = useState<VoicePhase>('RECOVERY')
  const [seconds, setSeconds] = useState(0)
  const [wave, setWave] = useState<number[]>([])
  const [notice, setNotice] = useState('')
  const runtime = useRef({ phase: 'RECOVERY' as VoicePhase, epoch: 0, cleanup: (() => {}) as () => void })
  const current = runtime.current
  const latest = useRef({ disabled, onAnswer })
  latest.current = { disabled, onAnswer }

  function move(event: VoiceEvent) {
    current.phase = voiceTransition(current.phase, event)
    setPhase(current.phase)
  }

  function cancel() {
    current.epoch++
    current.cleanup()
    current.cleanup = () => {}
    devices.mic?.getTracks().forEach(track => { track.enabled = false })
  }

  function interrupted() {
    cancel(); move('recover'); setNotice('Microphone or camera disconnected. Reconnect your devices before resuming.')
    onDeviceLoss()
  }

  async function speak() {
    if (latest.current.disabled || document.hidden) return
    if (current.phase === 'RECOVERY' || current.phase === 'ERROR') move('devices')
    if (current.phase !== 'READY') return
    cancel(); move('speak'); setNotice('')
    if (devices.context?.audioWorklet) void loadProcessor(devices.context).catch(() => undefined)
    const epoch = current.epoch
    const controller = new AbortController()
    let stop: (() => void) | undefined
    let timed = 0
    current.cleanup = () => { controller.abort(); stop?.(); window.clearTimeout(timed) }
    const done = (ok: boolean) => {
      if (epoch !== current.epoch) return
      if (!ok) setNotice('Spoken audio is unavailable. Read the written question and continue when ready.')
      void listen()
    }
    timed = window.setTimeout(() => done(false), 60_000)
    const introduction = takeWelcome(turn.turn_id)
      ? 'Welcome. I’m the HirePilot interview assistant. You can start answering as soon as I finish each question. '
      : ''
    const level = .8
    if (policy.speech === 'local') { stop = speakLocal(introduction + turn.question, level, done); return }
    if (policy.speech === 'fixture') {
      setNotice('Offline test tone · the interview question is shown in writing.')
      try {
        if (!devices.context) throw Error('Missing audio context')
        stop = tone(devices.context, level * .15)
        window.clearTimeout(timed)
        timed = window.setTimeout(() => done(true), 420)
      } catch { done(false) }
      return
    }
    if (introduction) stop = speakLocal(introduction, level, () => { void playServerQuestion() })
    else void playServerQuestion()

    async function playServerQuestion() {
      try {
        const blob = await api.audio(turn, controller.signal)
        if (epoch !== current.epoch) return
        const url = URL.createObjectURL(blob)
        const audio = new Audio(url)
        audio.volume = level
        audio.onended = () => done(true); audio.onerror = () => done(false)
        stop = () => { audio.onended = audio.onerror = null; audio.pause(); URL.revokeObjectURL(url) }
        await audio.play()
      } catch { done(false) }
    }
  }

  async function listen() {
    if (current.phase !== 'INTERVIEWER_SPEAKING' || latest.current.disabled) return
    cancel(); move('spoken'); setSeconds(0)
    const epoch = current.epoch
    const ctx = devices.context, stream = devices.mic
    if (!ctx || !stream || !live(stream) || (policy.mode === 'proctored' && !live(devices.camera))) { interrupted(); return }
    try {
      await ctx.resume()
      await loadProcessor(ctx)
      if (epoch !== current.epoch || latest.current.disabled) return
      const source = ctx.createMediaStreamSource(stream)
      const node = new AudioWorkletNode(ctx, 'candidate-pcm')
      const mute = ctx.createGain(); mute.gain.value = 0
      source.connect(node); node.connect(mute); mute.connect(ctx.destination)
      const max = Math.min(120, policy.max_answer_seconds) * 1000
      const startWindow = 10_000
      const boundaryGrace = MIN_SPEECH_MS + 2048 / ctx.sampleRate * 1000
      const watchdog = window.setTimeout(finish, max)
      current.cleanup = () => {
        window.clearTimeout(watchdog)
        node.port.onmessage = null; node.port.close(); source.disconnect(); node.disconnect(); mute.disconnect()
      }
      stream.getTracks().forEach(track => { track.enabled = true })
      const detector = new VoiceDetector()
      const preRoll: Float32Array[] = [], frames: Float32Array[] = []
      let preRollMs = 0, listenedMs = 0, recordedMs = 0, rendered = 0
      const maxSamples = (16 * 1024 * 1024 - 44) / 2
      function finish() {
        if (epoch !== current.epoch || latest.current.disabled) return
        move('finish'); cancel()
        latest.current.onAnswer(detector.started && frames.length
          ? { kind: 'audio', blob: pcmWave(frames, ctx!.sampleRate), filename: 'answer.wav' }
          : { kind: 'no-speech' })
      }
      node.port.onmessage = ({ data }: MessageEvent<Float32Array>) => {
        if (epoch !== current.epoch || latest.current.disabled) return
        const ms = data.length / ctx.sampleRate * 1000
        const level = rms(data)
        listenedMs += ms
        const signal = detector.sample(level, ms)
        if (++rendered % 2 === 0) setWave(values => [...values.slice(-19), Math.max(2, Math.min(100, level * 850))])
        if (signal.signal === 'listening') {
          preRoll.push(data); preRollMs += ms
          while (preRollMs > PRE_ROLL_MS + ms && preRoll.length) preRollMs -= preRoll.shift()!.length / ctx.sampleRate * 1000
          if (listenedMs >= startWindow + boundaryGrace) finish()
          return
        }
        if (signal.signal === 'started') { move('onset'); setNotice(''); frames.push(...preRoll); recordedMs = preRollMs }
        const availableSamples = Math.floor(Math.min(maxSamples - recordedMs * ctx.sampleRate / 1000,
          Math.min(ms, max - listenedMs + ms) * ctx.sampleRate / 1000))
        if (availableSamples > 0) frames.push(data.length <= availableSamples ? data : data.slice(0, availableSamples))
        recordedMs += ms
        if (signal.signal === 'silence') { move('quiet'); setSeconds(Math.ceil((SILENCE_MS - signal.silenceMs) / 1000)) }
        else if (signal.signal === 'speaking') { move('resumed'); setSeconds(0) }
        if (signal.signal === 'finished' || listenedMs >= max || recordedMs * ctx.sampleRate / 1000 >= maxSamples) finish()
      }
    } catch {
      if (epoch === current.epoch) interrupted()
    }
  }

  useEffect(() => {
    const tracks = [...devices.mic?.getTracks() ?? [], ...devices.camera?.getTracks() ?? []]
    tracks.forEach(track => track.addEventListener('ended', interrupted))
    return () => {
      tracks.forEach(track => track.removeEventListener('ended', interrupted))
      cancel()
    }
    // Each question owns its own audio resources and is mounted with its turn ID as the key.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])
  useEffect(() => {
    if (disabled && !['SUBMITTING', 'QUESTION_LOADING', 'RECOVERY'].includes(current.phase)) { cancel(); move('recover') }
    if (!disabled && current.phase === 'SUBMITTING') move('recover')
    const timer = window.setTimeout(() => {
      if (!disabled && current.phase === 'RECOVERY') void speak()
    }, 0)
    return () => window.clearTimeout(timer)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [disabled])
  useEffect(() => {
    const hidden = () => {
      if (document.hidden && !['SUBMITTING', 'QUESTION_LOADING'].includes(current.phase)) { cancel(); move('recover') }
    }
    document.addEventListener('visibilitychange', hidden)
    return () => document.removeEventListener('visibilitychange', hidden)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const working = ['RECORDING_ANSWER', 'SILENCE_DETECTED'].includes(phase)
  return <section className="voice-interviewer" aria-label="AI interviewer">
    <div className="voice-heading"><h2>AI interviewer</h2><span className="voice-status" role="status">{labels[phase]}</span></div>
    {notice && <p role="status">{notice}</p>}
    {phase === 'SILENCE_DETECTED' && <p>Answer finishes in <strong>{seconds}s</strong> if you stay silent.</p>}
    {(working || phase === 'WAITING_FOR_SPEECH') && <div className="voice-wave" aria-hidden="true">
      {(wave.length ? wave : [2, 2, 2, 2, 2]).map((value, index) => <span key={index} style={{ height: `${Math.max(4, value * .33)}px` }} />)}
    </div>}
  </section>
}
