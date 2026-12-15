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

export function CandidateCamera({ api, onWithdraw, initialStream, onDisconnect, onFrameResult, onCameraViolation }: {
  api: CandidateApi; onWithdraw?: () => Promise<void>; initialStream?: MediaStream; onDisconnect?: () => void
  onFrameResult?: (result: Awaited<ReturnType<CandidateApi['frame']>>) => void
  onCameraViolation?: (reason: 'multiple_faces_client' | 'head_turned_client') => void
}) {
  const video = useRef<HTMLVideoElement>(null)
  const resources = useRef<{ stream?: MediaStream; controller?: AbortController; generation: number }>({ generation: 0 })
  const [phase, setPhase] = useState<'idle' | 'permission' | 'live' | 'withdrawing'>(initialStream ? 'live' : 'idle')
  const [notice, setNotice] = useState('')
  const [localNotice, setLocalNotice] = useState('')
  const [enforcementNotice, setEnforcementNotice] = useState('')
  const absentAt = useRef<number | undefined>(undefined)
  useEffect(() => {
    if (!initialStream || phase !== 'live' || !onCameraViolation) return
    let stopped = false
    let timer: number | undefined
    let close: (() => void) | undefined
    void import('./camera-landmarks').then(async ({ createCameraLandmarker, CameraObservations, headPose }) => {
      if (stopped) return
      const landmarker = await createCameraLandmarker()
      if (stopped) { landmarker.close(); return }
      close = () => landmarker.close()
      const observations = new CameraObservations()
      const canvas = document.createElement('canvas')
      canvas.width = 320
      canvas.height = 240
      const context = canvas.getContext('2d')
      if (!context) throw new Error('Camera canvas unavailable')
      let lastVideoTime = -1
      timer = window.setInterval(() => {
        const element = video.current
        if (document.hidden || !element || element.readyState < 2 || element.currentTime === lastVideoTime) return
        lastVideoTime = element.currentTime
        try {
          context.drawImage(element, 0, 0, 320, 240)
          const now = performance.now()
          const frame = landmarker.detectForVideo(canvas, now)
          absentAt.current = frame.faceLandmarks.length === 0 ? now : undefined
          const status = observations.sample(frame.faceLandmarks.length,
            headPose(frame.facialTransformationMatrixes[0]?.data), now)
          setLocalNotice(status.returnToScreen
            ? 'Face the screen now. The interview will end if you stay turned away.'
            : status.lookForward ? 'Face the screen and keep your face clearly visible.' : '')
          if (status.multipleFaces || status.sustainedHeadTurn) {
            window.clearInterval(timer)
            onCameraViolation(status.multipleFaces ? 'multiple_faces_client' : 'head_turned_client')
          }
        } catch {
          absentAt.current = undefined
          window.clearInterval(timer)
          setLocalNotice('Local camera analysis is unavailable. Standard camera checks are still active.')
        }
      }, 350)
    }).catch(() => {
      if (!stopped) setLocalNotice('Local camera analysis is unavailable. Standard camera checks are still active.')
    })
    return () => {
      stopped = true
      absentAt.current = undefined
      window.clearInterval(timer)
      close?.()
    }
  }, [initialStream, onCameraViolation, phase])
  useEffect(() => {
    const current = resources.current
    const ended = () => { setPhase('idle'); setNotice('The camera disconnected. Check permissions and reconnect.'); onDisconnect?.() }
    if (initialStream) {
      current.stream = initialStream
      if (video.current) video.current.srcObject = initialStream
      initialStream.getVideoTracks().forEach(track => track.addEventListener('ended', ended))
    }
    return () => {
      initialStream?.getVideoTracks().forEach(track => track.removeEventListener('ended', ended))
      if (initialStream) { current.controller?.abort(); current.stream = undefined }
      else stopCamera(current)
    }
  }, [initialStream, onDisconnect])
  useEffect(() => {
    if (phase !== 'live') return
    const controller = new AbortController()
    resources.current.controller = controller
    const canvas = document.createElement('canvas')
    canvas.width = 320
    canvas.height = 240
    let pending = false
    let unclearFrames = 0
    const timer = window.setInterval(async () => {
      const element = video.current
      if (pending || document.hidden || !element || element.readyState < 2) return
      pending = true
      try {
        const context = canvas.getContext('2d')
        if (context) {
          context.drawImage(element, 0, 0, 320, 240)
          const localFaceAbsent = absentAt.current !== undefined && performance.now() - absentAt.current < 1000
          const result = await api.frame(canvas.toDataURL('image/jpeg', 0.55), controller.signal, localFaceAbsent)
          if (controller.signal.aborted) return
          if (initialStream && result.status === 'success' && result.observations) {
            const unclear = result.observations.some(flag => flag === 'NO_FACE_OBSERVED' || flag === 'FACE_PROFILE_OBSERVED')
            unclearFrames = unclear ? unclearFrames + 1 : 0
            setNotice(unclearFrames >= 2 ? 'Face the screen and keep your face clearly visible in the camera.' : '')
            setEnforcementNotice((result.camera_missing_seconds ?? 0) >= 4
              ? 'Move back into the camera frame now. The interview will end if your face stays out of view.' : '')
          }
          onFrameResult?.(result)
        }
      } catch {
        if (!controller.signal.aborted) {
          setEnforcementNotice('')
          setNotice('A camera observation could not be sent. Your interview can continue.')
        }
      } finally {
        pending = false
      }
    }, initialStream ? 2000 : 5000)
    return () => { window.clearInterval(timer); controller.abort() }
  }, [api, initialStream, onFrameResult, phase])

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
    {phase === 'idle' && !initialStream && <button className="button secondary" type="button" onClick={() => void enable()}>Enable camera</button>}
    {onWithdraw && <button className="button secondary" type="button" disabled={phase === 'withdrawing'} onClick={async () => {
      stopCamera(resources.current)
      if (video.current) video.current.srcObject = null
      setPhase('withdrawing')
      try {
        await onWithdraw()
      } catch {
        setPhase('idle')
        setNotice('Camera is off on this device. Retry to confirm withdrawal with the server.')
      }
    }}>Withdraw camera consent</button>}
    <p role="status">{enforcementNotice || localNotice || notice}</p>
  </div>
}

function stopCamera(resources: { stream?: MediaStream; controller?: AbortController; generation: number }) {
  resources.generation += 1
  resources.controller?.abort()
  resources.stream?.getTracks().forEach((track) => track.stop())
  resources.stream = undefined
}
