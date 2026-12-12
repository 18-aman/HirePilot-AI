import { useEffect, useRef, useState } from 'react'
import type { Answer, CandidateApi, Question } from './candidate-api'

export function QuestionAudio({ api, turn }: { api: CandidateApi; turn: Question }) {
  const [url, setUrl] = useState('')
  const [status, setStatus] = useState('')
  const load = useRef<AbortController | null>(null)
  useEffect(() => () => load.current?.abort(), [])
  useEffect(() => () => { if (url) URL.revokeObjectURL(url) }, [url])

  async function prepare() {
    if (load.current) return
    const controller = new AbortController()
    load.current = controller
    setStatus('Loading question audio…')
    try {
      const audio = await api.audio(turn, controller.signal)
      if (!controller.signal.aborted) {
        setUrl(URL.createObjectURL(audio))
        setStatus('')
      }
    } catch {
      if (!controller.signal.aborted) setStatus('Audio is unavailable. You can read the question above.')
    } finally {
      load.current = null
    }
  }

  return <div className="candidate-media">
    {url ? <audio controls preload="metadata" aria-label="Question audio" src={url} />
      : <button className="button secondary" type="button" onClick={() => void prepare()}>Load question audio</button>}
    <p role="status">{status}</p>
  </div>
}

export function VoiceAnswer({ disabled, onRecording }: {
  disabled: boolean
  onRecording: (recording: Extract<Answer, { kind: 'audio' }> | null) => void
}) {
  const [phase, setPhase] = useState<'idle' | 'permission' | 'recording'>('idle')
  const [notice, setNotice] = useState('')
  const resources = useRef<{ stream?: MediaStream; recorder?: MediaRecorder; timer?: number; generation: number }>({ generation: 0 })

  useEffect(() => {
    if (!disabled) return
    dispose(resources.current)
    setPhase('idle')
  }, [disabled])
  useEffect(() => {
    const current = resources.current
    return () => dispose(current)
  }, [])

  async function start() {
    const current = resources.current
    const generation = ++current.generation
    setNotice('')
    onRecording(null)
    setPhase('permission')
    try {
      if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) throw new Error('unsupported')
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      if (generation !== current.generation) {
        stream.getTracks().forEach((track) => track.stop())
        return
      }
      current.stream = stream
      const type = ['audio/webm;codecs=opus', 'audio/ogg;codecs=opus', 'audio/mp4']
        .find((format) => MediaRecorder.isTypeSupported(format))
      const recorder = new MediaRecorder(stream, type ? { mimeType: type } : undefined)
      const chunks: Blob[] = []
      current.recorder = recorder
      recorder.ondataavailable = (event) => { if (event.data.size) chunks.push(event.data) }
      recorder.onerror = () => {
        dispose(current)
        setPhase('idle')
        setNotice('The recording failed. You can retry or type your answer.')
      }
      recorder.onstop = () => {
        if (generation !== current.generation) return
        const mime = recorder.mimeType || chunks[0]?.type || ''
        const blob = new Blob(chunks, { type: mime })
        const extension = mime.includes('ogg') ? 'ogg' : mime.includes('mp4') ? 'm4a' : mime.includes('webm') ? 'webm' : ''
        dispose(current)
        setPhase('idle')
        if (extension && blob.size && blob.size <= 16 * 1024 * 1024) {
          onRecording({ kind: 'audio', blob, filename: 'answer.' + extension })
          setNotice('Recording ready. Submit it or record again.')
        } else {
          setNotice('This recording could not be used. Use a shorter recording or type your answer.')
        }
      }
      recorder.start()
      setPhase('recording')
      current.timer = window.setTimeout(() => {
        if (recorder.state === 'recording') recorder.stop()
      }, 120_000)
    } catch {
      if (generation !== current.generation) return
      dispose(current)
      setPhase('idle')
      setNotice('Microphone access is unavailable. You can type your answer.')
    }
  }

  return <div className="candidate-media">
    {phase === 'idle' ? <button className="button secondary" type="button" disabled={disabled} onClick={() => void start()}>
      Record answer
    </button> : <button className="button secondary" type="button" onClick={() => {
      if (phase === 'recording' && resources.current.recorder?.state === 'recording') resources.current.recorder.stop()
      else { dispose(resources.current); setPhase('idle') }
    }}>{phase === 'recording' ? 'Stop recording' : 'Cancel microphone request'}</button>}
    <p role="status">{phase === 'recording' ? 'Recording. Limit 2 minutes.' : notice}</p>
  </div>
}

function dispose(resources: { stream?: MediaStream; recorder?: MediaRecorder; timer?: number; generation: number }) {
  resources.generation += 1
  window.clearTimeout(resources.timer)
  if (resources.recorder?.state === 'recording') resources.recorder.stop()
  resources.stream?.getTracks().forEach((track) => track.stop())
  resources.stream = undefined
  resources.recorder = undefined
}

export function CandidateCamera({ api, onWithdraw }: { api: CandidateApi; onWithdraw: () => Promise<void> }) {
  const video = useRef<HTMLVideoElement>(null)
  const resources = useRef<{ stream?: MediaStream; controller?: AbortController; generation: number }>({ generation: 0 })
  const [phase, setPhase] = useState<'idle' | 'permission' | 'live' | 'withdrawing'>('idle')
  const [notice, setNotice] = useState('')
  useEffect(() => {
    const current = resources.current
    return () => stopCamera(current)
  }, [])
  useEffect(() => {
    if (phase !== 'live') return
    const controller = new AbortController()
    resources.current.controller = controller
    const canvas = document.createElement('canvas')
    canvas.width = 320
    canvas.height = 240
    let pending = false
    const timer = window.setInterval(async () => {
      const element = video.current
      if (pending || document.hidden || !element || element.readyState < 2) return
      pending = true
      try {
        const context = canvas.getContext('2d')
        if (context) {
          context.drawImage(element, 0, 0, 320, 240)
          await api.frame(canvas.toDataURL('image/jpeg', 0.55), controller.signal)
        }
      } catch {
        if (!controller.signal.aborted) setNotice('A camera observation could not be sent. Your interview can continue.')
      } finally {
        pending = false
      }
    }, 5000)
    return () => { window.clearInterval(timer); controller.abort() }
  }, [api, phase])

  async function enable() {
    const current = resources.current
    const generation = ++current.generation
    setPhase('permission')
    setNotice('')
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ video: { width: 320, height: 240 }, audio: false })
      if (generation !== current.generation) {
        stream.getTracks().forEach((track) => track.stop())
        return
      }
      current.stream = stream
      if (video.current) video.current.srcObject = stream
      for (const track of stream.getVideoTracks()) track.onended = () => {
        if (generation !== current.generation) return
        stopCamera(current)
        setPhase('idle')
        setNotice('The camera disconnected. Your interview can continue.')
      }
      setPhase('live')
    } catch {
      if (generation !== current.generation) return
      setPhase('idle')
      setNotice('Camera access is unavailable. Your interview can continue.')
    }
  }

  return <div className="candidate-media">
    <video ref={video} muted autoPlay playsInline hidden={phase !== 'live'} aria-label="Camera preview" />
    {phase === 'idle' && <button className="button secondary" type="button" onClick={() => void enable()}>Enable camera</button>}
    <button className="button secondary" type="button" disabled={phase === 'withdrawing'} onClick={async () => {
      stopCamera(resources.current)
      if (video.current) video.current.srcObject = null
      setPhase('withdrawing')
      try {
        await onWithdraw()
      } catch {
        setPhase('idle')
        setNotice('Camera is off on this device. Retry to confirm withdrawal with the server.')
      }
    }}>Withdraw camera consent</button>
    <p role="status">{notice}</p>
  </div>
}

function stopCamera(resources: { stream?: MediaStream; controller?: AbortController; generation: number }) {
  resources.generation += 1
  resources.controller?.abort()
  resources.stream?.getTracks().forEach((track) => track.stop())
  resources.stream = undefined
}
