import { useCallback, useEffect, useMemo, useReducer, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { ConfirmDialog } from '../components/confirm-dialog'
import { useLocation, useSearchParams } from 'react-router'
import { candidateApi, CandidateError, deadlineFromServer } from '../features/candidate-api'
import type { Answer, Invitation, Lifecycle, Question, VoicePolicy } from '../features/candidate-api'
import { CandidateCamera, QuestionAudio, VoiceAnswer } from '../features/candidate-media'
import { DeviceSetup, releaseDevices } from '../features/voice-devices'
import type { Devices } from '../features/voice-devices'
import { speakLocal, VoiceInterview } from '../features/voice-interview'

type View = { phase: 'checking' } | { phase: 'ready'; invitation: Invitation } |
  { phase: 'active'; turn: Question; deadline: number } |
  { phase: 'closed'; message: string; saved: boolean }
type Operation = 'checking' | 'starting' | 'submitting' | 'recovering' | 'ending'
type State = { view: View; operation?: Operation; error?: string }
type Action = { type: 'view'; view: View } | { type: 'operation'; operation?: Operation } |
  { type: 'settle'; error?: string } | { type: 'withdraw' }

function reducer(state: State, action: Action): State {
  switch (action.type) {
    case 'view': return { ...state, view: action.view, error: undefined }
    case 'operation': return { ...state, operation: action.operation, error: undefined }
    case 'settle': return { ...state, operation: undefined, error: action.error }
    case 'withdraw': return state.view.phase === 'active'
      ? { ...state, view: { ...state.view, turn: { ...state.view.turn, proctor_consent: false } } } : state
  }
}

const message = (problem: unknown) => problem instanceof CandidateError ? problem.message : 'The interview could not be updated. Try again.'
const unavailable = (problem: unknown) => problem instanceof CandidateError && [404, 410].includes(problem.status)
const closed = (text: string, saved = false): View => ({ phase: 'closed', message: text, saved })

export function CandidatePage() {
  const [params] = useSearchParams()
  const mailedLink = new URLSearchParams(useLocation().hash.slice(1))
  const token = (mailedLink.get('token') ?? params.get('token'))?.trim()
  const mailedProof = mailedLink.get('verify') ?? ''
  const proof = /^[0-9a-f]{64}$/.test(mailedProof) ? mailedProof : undefined
  return <main className="candidate-shell">
    <header className="candidate-header"><span>HirePilot</span><span>Candidate interview</span></header>
    {token && token.length <= 200 ? <CandidateSession key={token} token={token} proof={proof} />
      : <section className="candidate-panel"><h1>Invitation link required</h1><p>Open the interview link from your recruiter.</p></section>}
  </main>
}

function CandidateSession({ token, proof }: { token: string; proof?: string }) {
  const api = useMemo(() => candidateApi(token, proof), [token, proof])
  const [state, dispatch] = useReducer(reducer, { view: { phase: 'checking' } })
  const { view, operation, error } = state
  const lock = useRef(false)
  const mounted = useRef(false)
  const retry = useRef<{ turnID: string; answer: Answer } | null>(null)
  const requestedExpiry = useRef('')
  const withdrawn = useRef(false)
  const questionHeading = useRef<HTMLHeadingElement>(null)
  const terminalHeading = useRef<HTMLHeadingElement>(null)
  const previousTurn = useRef<string | undefined>(undefined)
  const [uncertain, setUncertain] = useState(false)
  const [now, setNow] = useState(() => performance.now())
  const [voice, setVoice] = useState<VoicePolicy>()
  const [devicesReady, setDevicesReady] = useState(false)
  const [fullscreen, setFullscreen] = useState(Boolean(document.fullscreenElement))
  type IntegrityEvent = 'tab_switch' | 'left_fullscreen' | 'multiple_faces_client' | 'head_turned_client'
  const [integrityPending, setIntegrityPending] = useState<IntegrityEvent>()
  const integrityEvent = useRef<IntegrityEvent>(undefined)
  const integritySending = useRef(false)
  const enteredFullscreen = useRef(false)
  const terminalConfirmed = useRef(false)
  const devices = useRef<Devices>({})
  const startedHere = useRef(false)
  const welcomeTurn = useRef<string>(undefined)
  const takeWelcome = useCallback((turnID: string) => {
    if (welcomeTurn.current !== turnID) return false
    welcomeTurn.current = undefined
    return true
  }, [])
  const onDeviceLoss = useCallback(() => {
    startedHere.current = false
    releaseDevices(devices.current)
    setDevicesReady(false)
  }, [])
  const proctored = voice?.mode === 'proctored'
  useEffect(() => { const current = devices.current; return () => releaseDevices(current) }, [])

  const transition = useCallback((result: Lifecycle) => {
    if (!mounted.current || terminalConfirmed.current || result.status === 'ready') return
    if (result.status === 'terminated') {
      terminalConfirmed.current = true
      retry.current = null
      setUncertain(false)
      dispatch({ type: 'view', view: closed(result.reason === 'timeout'
        ? 'Time ran out. Your interview was marked incomplete, and your saved answers are available to your recruiter.'
        : ['tab_switch', 'multiple_faces', 'left_fullscreen', 'multiple_faces_client', 'face_out_of_frame', 'head_turned_client'].includes(result.reason ?? '')
          ? 'The interview ended after a proctoring interruption. It was marked incomplete and your saved answers are available to your recruiter.'
        : result.reason === 'termination'
          ? 'You ended the test early. Your interview was marked incomplete, and your saved answers are available to your recruiter.'
          : 'Your interview has ended. Any saved answers are available to your recruiter.', true) })
      return
    }
    if (retry.current && retry.current.turnID !== result.turn_id) retry.current = null
    setUncertain(Boolean(retry.current))
    setNow(performance.now())
    const turn = withdrawn.current ? { ...result, proctor_consent: false } : result
    dispatch({ type: 'view', view: { phase: 'active', turn, deadline: deadlineFromServer(turn) } })
  }, [])

  const check = useCallback(async (signal?: AbortSignal) => {
    const invite = await api.invitation(signal)
    if (signal?.aborted || !mounted.current) return
    if (invite.status === 'ready') dispatch({ type: 'view', view: { phase: 'ready', invitation: invite } })
    else if (invite.status === 'terminated') transition({ status: 'terminated', message: '', reason: invite.reason })
    else {
      const result = await api.resume(signal)
      if (!signal?.aborted) {
        if (result.status === 'ready') throw new CandidateError(0, 'The interview changed while opening. Check the invitation again.')
        transition(result)
      }
    }
    if (invite.status !== 'terminated') setVoice(invite.voice)
  }, [api, transition])

  const execute = useCallback(async (kind: Operation, work: () => Promise<void>) => {
    if (lock.current) return
    lock.current = true
    dispatch({ type: 'operation', operation: kind })
    try {
      await work()
      if (mounted.current) dispatch({ type: 'settle' })
    } catch (problem) {
      if (!mounted.current) return
      if (unavailable(problem)) {
        retry.current = null
        setUncertain(false)
        dispatch({ type: 'view', view: closed('This invitation is unavailable. Ask your recruiter for help.') })
        dispatch({ type: 'settle' })
      } else {
        const wait = problem instanceof CandidateError && problem.retryAfter
        dispatch({ type: 'settle', error: message(problem) + (wait ? ` Wait ${wait} seconds before trying again.` : '') })
      }
    } finally {
      lock.current = false
    }
  }, [])

  useEffect(() => {
    const controller = new AbortController()
    mounted.current = true
    void check(controller.signal).catch((problem) => {
      if (controller.signal.aborted) return
      if (unavailable(problem)) dispatch({ type: 'view', view: closed('This invitation is invalid or has expired. Contact your recruiter.') })
      else dispatch({ type: 'settle', error: message(problem) })
    })
    return () => { mounted.current = false; controller.abort(); retry.current = null }
  }, [check])

  const refresh = useCallback(async () => {
    const result = await api.resume()
    if (result.status === 'ready') await check()
    else transition(result)
    return result
  }, [api, check, transition])
  const isActive = view.phase === 'active'
  const onFrameResult = useCallback((result: Awaited<ReturnType<typeof api.frame>>) => {
    if (result.status === 'terminated') transition(result)
  }, [transition])
  const enterFullscreen = async () => {
    const shell = document.querySelector<HTMLElement>('.candidate-shell')
    await shell?.requestFullscreen?.()
    if (!document.fullscreenElement) throw new CandidateError(0, 'Full screen is required. Use a browser that supports full screen and try again.')
    enteredFullscreen.current = true
    setFullscreen(true)
  }
  useEffect(() => {
    const sync = () => setFullscreen(Boolean(document.fullscreenElement))
    document.addEventListener('fullscreenchange', sync)
    return () => document.removeEventListener('fullscreenchange', sync)
  }, [])
  const submitIntegrity = useCallback((reason: IntegrityEvent) => {
    if (terminalConfirmed.current || integritySending.current) return
    const pending = integrityEvent.current ?? reason
    integrityEvent.current = pending
    integritySending.current = true
    setIntegrityPending(pending)
    void api.event(pending).then(transition).catch(() => {
      dispatch({ type: 'settle', error: 'Could not confirm the proctoring interruption. Reconnect to finish closing the interview.' })
    }).finally(() => { integritySending.current = false })
  }, [api, transition])
  useEffect(() => {
    if (!isActive || !proctored) return
    let timer: number | undefined
    let left = false
    const cancel = () => window.clearTimeout(timer)
    const visibility = () => {
      cancel()
      if (!enteredFullscreen.current) return
      if (document.hidden) {
        left = true
        timer = window.setTimeout(() => submitIntegrity('tab_switch'), 350)
      } else if (left) {
        left = false
        submitIntegrity('tab_switch')
      }
    }
    const fullscreenExit = () => {
      if (!enteredFullscreen.current || document.fullscreenElement || terminalConfirmed.current) return
      cancel()
      timer = window.setTimeout(() => submitIntegrity(document.hidden ? 'tab_switch' : 'left_fullscreen'), 350)
    }
    const online = () => { if (integrityEvent.current) submitIntegrity(integrityEvent.current) }
    document.addEventListener('fullscreenchange', fullscreenExit)
    document.addEventListener('visibilitychange', visibility)
    window.addEventListener('pagehide', cancel)
    window.addEventListener('online', online)
    fullscreenExit()
    return () => {
      cancel()
      document.removeEventListener('fullscreenchange', fullscreenExit)
      document.removeEventListener('visibilitychange', visibility)
      window.removeEventListener('pagehide', cancel)
      window.removeEventListener('online', online)
    }
  }, [isActive, proctored, submitIntegrity])
  const turnID = isActive ? view.turn.turn_id : undefined
  useEffect(() => {
    if (turnID && previousTurn.current !== turnID) questionHeading.current?.focus()
    previousTurn.current = turnID
    if (view.phase === 'closed') terminalHeading.current?.focus()
  }, [turnID, view.phase])
  useEffect(() => {
    if (view.phase !== 'closed') return
    releaseDevices(devices.current)
    if (enteredFullscreen.current && document.fullscreenElement) void document.exitFullscreen?.().catch(() => undefined)
    if (view.saved && startedHere.current && voice && voice.speech !== 'fixture') {
      return speakLocal('The interview has ended. Thank you for your time.', .8, () => {})
    }
  }, [view.phase, voice?.speech])
  useEffect(() => {
    if (!isActive) return
    const timer = window.setInterval(() => setNow(performance.now()), 250)
    const sync = () => {
      if (!document.hidden) void execute('recovering', async () => { await refresh() })
    }
    document.addEventListener('visibilitychange', sync)
    window.addEventListener('online', sync)
    return () => {
      window.clearInterval(timer)
      document.removeEventListener('visibilitychange', sync)
      window.removeEventListener('online', sync)
    }
  }, [execute, isActive, refresh])

  const remaining = view.phase === 'active' ? Math.max(0, Math.ceil((view.deadline - now) / 1000)) : null
  const finish = useCallback(async (event: 'timeout' | 'termination', active: Extract<View, { phase: 'active' }>) => {
    await execute('ending', async () => {
      try {
        transition(await api.event(event))
      } catch (problem) {
        if (event === 'timeout' && problem instanceof CandidateError && problem.timing) {
          requestedExpiry.current = ''
          transition({ ...active.turn, ...problem.timing })
          return
        }
        throw problem
      }
    })
  }, [api, execute, transition])
  useEffect(() => {
    if (view.phase !== 'active' || operation || remaining !== 0) return
    if (requestedExpiry.current === view.turn.expires_at) return
    requestedExpiry.current = view.turn.expires_at
    void finish('timeout', view)
  }, [finish, operation, remaining, view])

  async function send(turnID: string, answer: Answer) {
    retry.current = { turnID, answer }
    try {
      const result = await api.answer(turnID, answer)
      if (result.status === 'terminated') transition(result)
      else await refresh()
    } catch (problem) {
      if (!mounted.current) return
      if (problem instanceof CandidateError && [413, 415, 422].includes(problem.status)) {
        retry.current = null
        setUncertain(false)
      }
      else if (retry.current) {
        setUncertain(true)
        await refresh().catch(() => undefined)
      }
      throw problem
    }
  }

  let panel
  if (view.phase === 'checking') {
    panel = <><h1>Checking invitation</h1>{error
      ? <button type="button" className="button secondary" onClick={() => void execute('checking', () => check())} disabled={Boolean(operation)}>Try again</button>
      : <p role="status">Opening your interview…</p>}</>
  } else if (view.phase === 'closed') {
    panel = <><h1 tabIndex={-1} ref={terminalHeading}>{view.saved ? 'Interview ended' : 'Invitation unavailable'}</h1><p>{view.message}</p></>
  } else if (view.phase === 'ready') {
    panel = <Preflight invitation={view.invitation} busy={Boolean(operation)} devicesReady={!proctored || devicesReady}
      deviceSetup={proctored ? <DeviceSetup devices={devices.current} ready={setDevicesReady} /> : undefined} onStart={(profile, file) =>
      execute('starting', async () => {
        if (proctored) await enterFullscreen()
        const existing = await api.resume()
        if (existing.status !== 'ready') { transition(existing); return }
        const { text } = await api.pdf(file)
        try {
          startedHere.current = true
          const result = await api.start({ ...profile, resume_text: text })
          if (result.status === 'success') welcomeTurn.current = result.turn_id
          transition(result)
        } catch (problem) {
          const current = await api.resume().catch(() => null)
          if (current && current.status !== 'ready') transition(current)
          else throw problem
        }
      })} />
  } else {
    const { turn } = view
    const busy = Boolean(operation)
    const camera = turn.proctor_consent && remaining !== 0 && (!proctored || devicesReady) &&
      <CandidateCamera api={api} initialStream={proctored ? devices.current.camera : undefined} onFrameResult={onFrameResult}
        onCameraViolation={proctored ? submitIntegrity : undefined}
        onDisconnect={proctored ? onDeviceLoss : undefined} onWithdraw={proctored ? undefined : async () => {
          await api.stopMonitoring()
          withdrawn.current = true
          dispatch({ type: 'withdraw' })
        }} />
    panel = <>
      <div className="candidate-session-heading">
        <h1>Your interview</h1>
        <span className="candidate-timer" role="timer" aria-label="Time remaining" aria-live="off">
          {Math.floor((remaining ?? 0) / 60)}:{String((remaining ?? 0) % 60).padStart(2, '0')}
        </span>
      </div>
      <p role="status">{remaining === 0 ? 'Time has elapsed. Checking the interview status.'
        : remaining !== null && remaining <= 60 ? 'One minute or less remains.' : ''}</p>
      <div className={proctored ? 'candidate-current-question' : undefined}>
        <h2 tabIndex={-1} ref={questionHeading}>{turn.question}</h2>
        <p className="muted">{turn.completed_turns.length} saved {turn.completed_turns.length === 1 ? 'answer' : 'answers'}</p>
      </div>
      {!proctored && (!voice || voice.speech === 'server') && turn.audio_url && <QuestionAudio key={`audio:${turn.turn_id}`} api={api} turn={turn} />}
      {turn.pending_submission && <p role="status">An answer is waiting to finish. Recover it to continue.</p>}
      {uncertain && !turn.pending_submission && <p role="status">The last submission could not be confirmed. Check its status before retrying.</p>}
      <div className={proctored ? 'candidate-voice-layout' : undefined}>
      <div>
      {proctored && voice ? (turn.proctor_consent ? (devicesReady ? <VoiceInterview key={turn.turn_id} api={api} turn={turn}
        policy={voice} devices={devices.current} disabled={busy || !fullscreen || Boolean(integrityPending) || turn.pending_submission || uncertain || remaining === 0}
        takeWelcome={takeWelcome} onDeviceLoss={onDeviceLoss}
        onAnswer={answer => { startedHere.current = true; void execute('submitting', () => send(turn.turn_id, answer)) }} />
        : <DeviceSetup devices={devices.current} ready={setDevicesReady} active />)
        : <p role="status">Camera consent was withdrawn. Contact your recruiter for an authorized alternative.</p>)
        : <CandidateAnswerForm key={`answer:${turn.turn_id}`} disabled={busy || turn.pending_submission || uncertain || remaining === 0}
          onAnswer={(answer) => void execute('submitting', () => send(turn.turn_id, answer))} />}
      </div>
      {proctored && !fullscreen && !enteredFullscreen.current && <button type="button" className="button primary" disabled={busy || Boolean(integrityPending)}
        onClick={() => void execute('recovering', enterFullscreen)}>Enter full screen</button>}
      {proctored && camera && <aside className="candidate-camera-panel" aria-label="Interview camera">
        <h2>Your camera</h2>
        {camera}
      </aside>}
      </div>
      <div className="candidate-actions">
        {(turn.pending_submission || uncertain || error || remaining === 0) &&
          <button type="button" className="button secondary" disabled={busy}
            onClick={() => void execute('recovering', async () => {
              if (integrityPending) {
                transition(await api.event(integrityPending))
                return
              }
              const latest = await refresh()
              if (latest.status === 'success' && latest.pending_submission) {
                const result = await api.pending(latest.turn_id)
                if (result.status === 'terminated') transition(result)
                else {
                  retry.current = null
                  setUncertain(false)
                  await refresh()
                }
              }
            })}>{turn.pending_submission ? 'Recover saved answer' : 'Check interview status'}</button>}
        {uncertain && !turn.pending_submission && remaining !== 0 &&
          <button type="button" className="button secondary" disabled={busy}
            onClick={() => void execute('recovering', async () => {
              const original = retry.current
              const latest = await refresh()
              if (original && latest.status === 'success' && latest.turn_id === original.turnID) {
                if (latest.pending_submission) {
                  const result = await api.pending(latest.turn_id)
                  if (result.status === 'terminated') transition(result)
                  else { retry.current = null; setUncertain(false); await refresh() }
                } else await send(original.turnID, original.answer)
              }
            })}>Retry original answer</button>}
      </div>
      {!proctored && turn.completed_turns.length > 0 && <details className="candidate-history"><summary>Saved answers</summary>
        {turn.completed_turns.map((item) => <div key={item.turn_id}><h3>{item.question}</h3><p>{item.answer}</p></div>)}
      </details>}
      {!proctored && camera}
      {remaining !== 0 && <EndInterview busy={busy} voice={proctored} onEnd={() => void finish('termination', view)} />}
    </>
  }

  const operationText = operation === 'starting' ? 'Preparing your interview…' : operation === 'submitting' ? 'Saving and processing your answer…'
    : operation === 'recovering' ? 'Checking your saved answers…' : operation === 'ending' ? 'Confirming the interview status…' : 'Checking your invitation…'
  return <><div className="candidate-operation" role="status" aria-atomic="true">{operation && operationText}</div>
  <section className="candidate-panel">
    {error && <p className="candidate-error" role="alert">{view.phase === 'ready' && error.includes('Interview setup failed')
      ? 'The interview couldn’t prepare your first question. Your details are still here. Try Start interview again. If it keeps failing, contact your recruiter.'
      : error}</p>}
    {panel}
  </section></>
}

type Profile = { name: string; email: string; proctor_consent: boolean }

function Preflight({ invitation, busy, onStart, deviceSetup, devicesReady = true }: {
  invitation: Invitation; busy: boolean; onStart: (profile: Profile, file: File) => Promise<void>;
  deviceSetup?: React.ReactNode; devicesReady?: boolean
}) {
  const [file, setFile] = useState<File>()
  const [error, setError] = useState('')
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const fields = new FormData(event.currentTarget)
    if (!devicesReady) { setError('Complete the device check before starting.'); return }
    if (!file || !file.size || file.size > 5 * 1024 * 1024) {
      setError('Choose a PDF resume of 5 MB or less.')
      return
    }
    const name = String(fields.get('name')).trim()
    const email = String(fields.get('email')).trim()
    if (!name || !email) { setError('Enter your name and email.'); return }
    setError('')
    void onStart({ name, email, proctor_consent: fields.get('consent') === 'on' }, file)
  }
  return <>
    <h1>{invitation.role_name ? `Interview for ${invitation.role_name}` : 'Prepare for your interview'}</h1>
    {invitation.voice && <p>{invitation.voice.company ? `${invitation.voice.company} · ` : ''}{invitation.voice.duration_minutes} minutes · {invitation.voice.mode === 'proctored' ? 'Camera and microphone required' : 'Authorized accessible mode'}</p>}
    <p>Your interview timer starts after setup succeeds. {deviceSetup
      ? 'Speak after each question. If you stay quiet, the interview moves on. Once you start speaking, ten seconds of silence submits your answer.'
      : 'You can answer by typing or using your microphone.'}</p>
    {!deviceSetup && <p className="muted">Your browser only asks for microphone access when you choose to record. You can complete the interview using text.</p>}
    <p>If you need an accommodation or have trouble with your link, contact your recruiter before starting.</p>
    {deviceSetup && <p>Your microphone is used to check input level here. During the interview only finished answers are uploaded. Camera observations are separate from scoring.</p>}
    {deviceSetup && <p>Keep your face visible, face the screen, and stay in full screen. Leaving full screen, switching tabs, multiple faces, or staying turned away after a warning can end the interview and mark it incomplete.</p>}
    <div className={deviceSetup ? 'candidate-voice-layout candidate-preflight-layout' : undefined}>
    {deviceSetup}
    <form onSubmit={submit} className="candidate-form">
      <fieldset disabled={busy}>
        <label htmlFor="candidate-name">Full name</label>
        <input id="candidate-name" name="name" autoComplete="name" maxLength={200} required />
        <label htmlFor="candidate-email">Email on your invitation</label>
        <input id="candidate-email" name="email" type="email" autoComplete="email" defaultValue={invitation.email}
          readOnly={Boolean(invitation.email)} maxLength={254} required />
        <label htmlFor="candidate-resume">Resume PDF</label>
        <input id="candidate-resume" type="file" accept="application/pdf,.pdf" required aria-describedby="candidate-resume-help"
          onChange={(event) => setFile(event.currentTarget.files?.[0])} />
        <p id="candidate-resume-help">Upload a text-based PDF up to 5 MB. The interview service uses its text to prepare your questions.</p>
        <label className="candidate-consent">
          <input type="checkbox" name="consent" required={Boolean(deviceSetup)} />
          <span>{deviceSetup ? 'I consent to camera observations during this interview.' : 'Allow optional camera observations.'} The service analyzes occasional frames and discards them. Your recruiter can review observations in context. {deviceSetup ? 'Use End test at any time to stop the interview and release your devices.' : 'You can withdraw consent at any time.'}</span>
        </label>
        {error && <p className="candidate-error" role="alert">{error}</p>}
        <button className="button primary" type="submit" disabled={!devicesReady}>{busy ? 'Preparing interview…' : 'Start interview'}</button>
      </fieldset>
    </form>
    </div>
  </>
}

function CandidateAnswerForm({ disabled, onAnswer }: { disabled: boolean; onAnswer: (answer: Answer) => void }) {
  const [text, setText] = useState('')
  const [recording, setRecording] = useState<Extract<Answer, { kind: 'audio' }> | null>(null)
  return <div className="candidate-form">
    <form onSubmit={(event) => {
      event.preventDefault()
      if (!disabled && text.trim()) onAnswer({ kind: 'text', text: text.trim() })
    }}>
      <label htmlFor="candidate-answer">Your answer</label>
      <textarea id="candidate-answer" rows={5} value={text} onChange={(event) => setText(event.currentTarget.value)} disabled={disabled} />
      <button className="button primary" type="submit" disabled={disabled || !text.trim()}>Submit text answer</button>
    </form>
    <VoiceAnswer disabled={disabled} onRecording={setRecording} />
    {recording && <div className="candidate-actions">
      <button className="button primary" type="button" disabled={disabled} onClick={() => onAnswer(recording)}>Submit recording</button>
      <button className="button secondary" type="button" disabled={disabled} onClick={() => setRecording(null)}>Discard recording</button>
    </div>}
  </div>
}

function EndInterview({ busy, onEnd, voice }: { busy: boolean; onEnd: () => void; voice: boolean }) {
  const [confirm, setConfirm] = useState(false)
  return <div className="candidate-end">
    <button className="button secondary" type="button" disabled={busy} onClick={() => setConfirm(true)}>{voice ? 'End test' : 'End interview'}</button>
    {confirm && <ConfirmDialog title={voice ? 'End this test?' : 'End this interview?'}
      description="Ending now marks the interview incomplete. Saved answers are kept. Any unsent answer will be lost."
      confirmLabel={voice ? 'Confirm end test' : 'Confirm end interview'} cancelLabel="Continue interview" onCancel={() => setConfirm(false)}
      onConfirm={() => { setConfirm(false); onEnd() }} />}
  </div>
}
