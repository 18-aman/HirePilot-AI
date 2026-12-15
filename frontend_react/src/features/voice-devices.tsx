import { useEffect, useRef, useState } from 'react'

export type Devices = { mic?: MediaStream; camera?: MediaStream; context?: AudioContext; speakerChecked?: boolean }

export const micConstraints = { channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: true }

export function releaseDevices(devices: Devices) {
  devices.mic?.getTracks().forEach(track => track.stop())
  devices.camera?.getTracks().forEach(track => track.stop())
  if (devices.context && devices.context.state !== 'closed') void devices.context.close().catch(() => undefined)
  devices.mic = devices.camera = undefined
  devices.context = undefined
}

export const live = (stream?: MediaStream) => Boolean(stream?.getTracks().some(track => track.readyState === 'live'))

export function tone(context: AudioContext, volume = .15) {
  const oscillator = context.createOscillator()
  const gain = context.createGain()
  oscillator.frequency.value = 523
  gain.gain.value = volume
  oscillator.connect(gain); gain.connect(context.destination)
  oscillator.onended = () => { oscillator.disconnect(); gain.disconnect() }
  oscillator.start(); oscillator.stop(context.currentTime + .22)
  return () => { try { oscillator.stop() } catch { /* Already ended. */ } }
}

export function DeviceSetup({ devices, ready, active = false, cameraRequired = true }: {
  devices: Devices; ready: (value: boolean) => void; active?: boolean; cameraRequired?: boolean
}) {
  const [message, setMessage] = useState('')
  const [checking, setChecking] = useState(false)
  const [level, setLevel] = useState(0)
  const [speaker, setSpeaker] = useState(Boolean(devices.speakerChecked))
  const [playedTone, setPlayedTone] = useState(Boolean(devices.speakerChecked))
  const [version, refresh] = useState(0)
  const preview = useRef<HTMLVideoElement>(null)
  const mounted = useRef(false)
  const lock = useRef(false)
  const supported = typeof navigator.mediaDevices?.getUserMedia === 'function' &&
    typeof window.AudioContext === 'function' && typeof window.AudioWorkletNode === 'function'
  const mic = live(devices.mic), camera = live(devices.camera)
  useEffect(() => { mounted.current = true; return () => { mounted.current = false } }, [])
  useEffect(() => {
    ready(mic && (!cameraRequired || camera) && (active || speaker))
  }, [active, camera, cameraRequired, mic, ready, speaker])
  useEffect(() => {
    if (preview.current) preview.current.srcObject = devices.camera ?? null
    const tracks = [...devices.camera?.getTracks() ?? [], ...devices.mic?.getTracks() ?? []]
    const interrupted = () => { refresh(value => value + 1); setMessage('A device disconnected. Reconnect it and check permissions again.') }
    tracks.forEach(track => track.addEventListener('ended', interrupted))
    return () => tracks.forEach(track => track.removeEventListener('ended', interrupted))
  }, [devices, version])
  useEffect(() => {
    if (active || !devices.context || !devices.mic || !mic) return
    const ctx = devices.context
    const track = devices.mic.getAudioTracks()[0]
    const source = ctx.createMediaStreamSource(devices.mic)
    const analyser = ctx.createAnalyser()
    source.connect(analyser)
    const data = new Float32Array(analyser.fftSize)
    const timer = window.setInterval(() => {
      analyser.getFloatTimeDomainData(data)
      setLevel(Math.min(100, Math.sqrt(data.reduce((power, value) => power + value * value, 0) / data.length) * 650))
    }, 100)
    return () => { window.clearInterval(timer); source.disconnect(); analyser.disconnect(); if (track) track.enabled = false }
  }, [active, devices, mic, version])

  async function requestDevices() {
    if (lock.current) return
    lock.current = true; setChecking(true); setMessage('')
    try {
      devices.context ??= new AudioContext({ sampleRate: 16000 })
      await devices.context.resume()
      const stream = await navigator.mediaDevices.getUserMedia({ audio: micConstraints, video: cameraRequired ? { width: 320, height: 240 } : false })
      if (!mounted.current) { stream.getTracks().forEach(track => track.stop()); return }
      devices.mic?.getTracks().forEach(track => track.stop())
      devices.camera?.getTracks().forEach(track => track.stop())
      devices.mic = new MediaStream(stream.getAudioTracks())
      devices.camera = new MediaStream(stream.getVideoTracks())
      if (active) devices.mic.getTracks().forEach(track => { track.enabled = false })
      refresh(value => value + 1)
    } catch {
      if (mounted.current) setMessage('Could not access the required devices. Check browser permissions and reconnect them, or ask your recruiter for an alternative.')
    } finally { lock.current = false; if (mounted.current) setChecking(false) }
  }

  return <section className="voice-devices" aria-label="Device setup">
    <h2>{active ? 'Reconnect interview devices' : 'Device check'}</h2>
    {!supported && <p role="alert">This browser lacks the local voice tools required. Try a compatible browser or contact your recruiter.</p>}
    <p>Microphone: <strong>{mic ? 'Ready' : 'Needs permission'}</strong>{cameraRequired && <> · Camera: <strong>{camera ? 'Ready' : 'Needs permission'}</strong></>}</p>
    <div className="candidate-actions">
      <button type="button" className="button secondary" disabled={!supported || checking} onClick={() => void requestDevices()}>
        {checking ? 'Waiting for permission…' : cameraRequired ? 'Allow camera and microphone' : 'Allow microphone'}
      </button>
      {!active && <button type="button" className="button secondary" disabled={!supported || checking} onClick={() => {
        try {
          devices.context ??= new AudioContext({ sampleRate: 16000 })
          void devices.context.resume().then(() => {
            if (!mounted.current || !devices.context) return
            tone(devices.context)
            setPlayedTone(true)
            setMessage('If you heard the test tone, confirm below.')
          })
            .catch(() => setMessage('The speaker test could not play. Check your browser audio settings.'))
        } catch { setMessage('The speaker test could not play.') }
      }}>Play speaker test</button>}
    </div>
    {!active && <><label><input type="checkbox" checked={speaker} disabled={!playedTone} onChange={event => {
      devices.speakerChecked = event.target.checked; setSpeaker(event.target.checked)
    }} /> I can hear the speaker test</label>
    {mic && <div className="voice-level"><span>Microphone input</span><meter aria-label="Microphone input level" max={100} value={level} /></div>}
    {camera && <video ref={preview} muted autoPlay playsInline aria-label="Setup camera preview" />}</>}
    {message && <p role="status">{message}</p>}
  </section>
}
