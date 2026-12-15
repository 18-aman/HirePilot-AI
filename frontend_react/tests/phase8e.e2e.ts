import { expect, test } from '@playwright/test'
import type { Page } from '@playwright/test'
import AxeBuilder from '@axe-core/playwright'
import { spawn } from 'node:child_process'
import type { ChildProcessWithoutNullStreams } from 'node:child_process'
import { createHmac, randomUUID } from 'node:crypto'
import { once } from 'node:events'
import { mkdir } from 'node:fs/promises'
import { resolve } from 'node:path'

const api = 'http://127.0.0.1:8185'
const root = resolve('..')
const python = resolve(root, '.venv', 'Scripts', 'python.exe')
const schema = 'phase8e_' + randomUUID().replaceAll('-', '')
const screenshots = process.env.HIREPILOT_FIXTURE_SCREENSHOTS
  ? resolve(process.env.HIREPILOT_FIXTURE_SCREENSHOTS)
  : resolve(root, 'docs', 'phase8e-screenshots')
let server: ChildProcessWithoutNullStreams | undefined

async function start(cacheUnavailable = false, voice = false, verifyEmail = false) {
  // Never re-use an unknown process on the fixed fixture port.
  expect(await fetch(api + '/keep-alive').then(() => true, () => false)).toBe(false)
  const args = ['tests/phase8e_server.py', schema]
  if (cacheUnavailable) args.push('--cache-unavailable')
  if (voice) args.push('--voice')
  if (verifyEmail) args.push('--verify-email')
  const child = spawn(python, args, { cwd: root, windowsHide: true })
  server = child
  let diagnostics = ''
  child.stdout.resume()
  child.stderr.on('data', (chunk: Buffer) => { diagnostics += chunk.toString() })
  await expect.poll(async () => {
    if (child.exitCode !== null) throw new Error('Fixture backend exited. Check Python runtime dependencies and the isolated Docker services.')
    return fetch(api + '/keep-alive').then((response) => response.status, () => 0)
  }, { timeout: 20_000 }).toBe(200).catch((problem: unknown) => {
    if (diagnostics.includes('Application startup failed')) throw new Error('Fixture backend could not initialize the test schema.')
    throw problem
  })
}

async function stop() {
  if (!server || server.exitCode !== null) return
  const exited = once(server, 'exit')
  server.stdin.end('stop\n')
  await exited
}

test.afterAll(stop)

test('a private emailed invitation verifies access across the candidate flow', async ({ browser, request }) => {
  await stop()
  await start(false, false, true)
  const registration = await request.post(api + '/auth/register', {
    data: { email: 'mail-recruiter@example.test', password: randomUUID() },
  })
  expect(registration.ok()).toBe(true)
  const headers = { Authorization: 'Bearer ' + (await registration.json()).access_token }
  const email = 'mail-candidate@example.test'
  const created = await request.post(api + '/recruiter/sessions', {
    headers, data: { role_name: 'Synthetic mail engineer', job_description: 'Synthetic backend role.', candidate_emails: [email] },
  })
  expect(created.ok()).toBe(true)
  const [row] = await created.json()
  expect(row).toMatchObject({ email_status: 'queued', email_verification_required: true })
  expect((await request.get(api + '/session/' + row.session_id)).status()).toBe(403)
  const emailedLink = (sessionId: string) => {
    const proof = createHmac('sha256', Buffer.from('a1'.repeat(32), 'hex'))
      .update('hirepilot-invitation-v1\0' + sessionId).digest('hex')
    return '/app/candidate#' + new URLSearchParams({ token: sessionId, verify: proof })
  }
  const page = await browser.newPage()
  await page.goto(emailedLink(row.session_id))
  await expect(page.getByRole('heading', { name: 'Interview for Synthetic mail engineer' })).toBeVisible()
  const fixture = await request.get(api + '/__fixture/resume.pdf')
  await page.getByLabel('Full name').fill('Synthetic Candidate')
  await page.getByLabel('Resume PDF').setInputFiles({ name: 'resume.pdf', mimeType: 'application/pdf', buffer: await fixture.body() })
  await page.getByRole('button', { name: 'Start interview' }).click()
  await expect(page.getByRole('heading', { name: 'Question: Idempotency?' })).toBeVisible()
  await page.reload()
  await expect(page.getByRole('heading', { name: 'Question: Idempotency?' })).toBeVisible()
  expect((await request.get(api + '/session/' + row.session_id + '/resume')).status()).toBe(403)
  await page.getByRole('button', { name: 'End interview', exact: true }).click()
  await page.getByRole('button', { name: 'Confirm end interview' }).click()
  await expect(page.getByRole('heading', { name: 'Interview ended' })).toBeVisible()
  const repeat = await request.post(api + '/recruiter/sessions', {
    headers, data: { role_name: 'Synthetic mail engineer', job_description: 'Synthetic backend role, second round.', candidate_emails: [email] },
  })
  expect(repeat.ok()).toBe(true)
  const [second] = await repeat.json()
  expect(second.session_id).not.toBe(row.session_id)
  await page.goto(emailedLink(second.session_id))
  await page.getByLabel('Full name').fill('Synthetic Candidate')
  await page.getByLabel('Resume PDF').setInputFiles({ name: 'resume.pdf', mimeType: 'application/pdf', buffer: await fixture.body() })
  await page.getByRole('button', { name: 'Start interview' }).click()
  await expect(page.getByRole('heading', { name: 'Your interview' })).toBeVisible()
  await expect(page.getByRole('heading', { name: /Idempotency/i })).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Question: Idempotency?', exact: true })).toHaveCount(0)
  await page.close()
  await stop()
})

test('voice rehearsal checks devices, detects answers, recovers after refresh and completes', async ({ browser, request }) => {
  test.setTimeout(200_000)
  await stop()
  await start(false, true)
  const voicePassword = randomUUID()
  const registration = await request.post(api + '/auth/register', {
    data: { email: 'voice-recruiter@example.test', password: voicePassword },
  })
  expect(registration.ok()).toBe(true)
  const recruiter = await browser.newPage()
  await recruiter.goto('/app/login')
  await recruiter.getByLabel('Work email').fill('voice-recruiter@example.test')
  await recruiter.getByLabel('Password').fill(voicePassword)
  await recruiter.getByRole('button', { name: 'Sign in' }).click()
  await recruiter.getByRole('link', { name: 'Jobs', exact: true }).click()
  await recruiter.getByRole('link', { name: 'Create job' }).click()
  await recruiter.getByLabel('Job title').fill('Synthetic voice engineer')
  await recruiter.getByLabel('Job description').fill('Design, test, and operate resilient synthetic services.')
  await recruiter.getByLabel('Interview competencies').fill('Failure isolation\nWorkload design\nIncident handling\nVersioning\nObservability')
  await recruiter.getByRole('button', { name: 'Save job' }).click()
  await recruiter.getByRole('button', { name: 'Activate job' }).click()
  await recruiter.getByRole('link', { name: 'Invite candidates' }).click()
  await recruiter.getByLabel('Candidate emails').fill('voice@example.test')
  const invitation = recruiter.waitForResponse(response => /\/jobs\/[^/]+\/invitations$/.test(response.url()) && response.request().method() === 'POST')
  await recruiter.getByRole('button', { name: 'Create invitations' }).click()
  const issued = await invitation
  expect(issued.ok()).toBe(true)
  const [row] = await issued.json()
  await recruiter.close()
  const withoutConsent = await request.post(api + '/interview/start', { data: {
    session_id: row.session_id, email: 'voice@example.test', name: 'Synthetic Voice Candidate',
    resume_text: 'Synthetic candidate experienced in service reliability and transactions.',
    proctor_consent: false,
  } })
  expect(withoutConsent.status()).toBe(422)
  expect((await withoutConsent.json()).detail).toContain('requires camera consent')
  const context = await browser.newContext({ viewport: { width: 1280, height: 960 }, reducedMotion: 'reduce' })
  const page = await context.newPage()
  let submissions = 0
  let skipped = 0
  page.on('request', outgoing => {
    if (outgoing.url().endsWith('/api/interview/answer/audio')) submissions++
    if (outgoing.url().endsWith('/api/interview/answer/no-speech')) skipped++
  })
  await page.addInitScript(() => {
    Object.defineProperty(window, 'SpeechSynthesisUtterance', { value: function (this: { text: string }, text: string) {
      this.text = text
    } })
    Object.defineProperty(speechSynthesis, 'getVoices', { value: () => [{ lang: 'en-US', localService: true }] })
    Object.defineProperty(speechSynthesis, 'speak', { value: (phrase: SpeechSynthesisUtterance) => {
      const lines: string[] = JSON.parse(sessionStorage.getItem('fixture-spoken') ?? '[]')
      sessionStorage.setItem('fixture-spoken', JSON.stringify([...lines, phrase.text]))
      window.setTimeout(() => phrase.onend?.(new Event('end') as SpeechSynthesisEvent), 100)
    } })
    let fullscreen: Element | null = null
    Object.defineProperty(document, 'fullscreenElement', { get: () => fullscreen })
    HTMLElement.prototype.requestFullscreen = async function () {
      fullscreen = this
      document.dispatchEvent(new Event('fullscreenchange'))
    }
    document.exitFullscreen = async () => {
      fullscreen = null
      document.dispatchEvent(new Event('fullscreenchange'))
    }
    let permissions = 0
    let port: { onmessage?: (event: { data: Float32Array }) => void } | undefined
    let sampleRate = 16_000
    Object.defineProperty(navigator.mediaDevices, 'getUserMedia', { value: async () => {
      if (!permissions++) throw new DOMException('Simulated denial', 'NotAllowedError')
      const audio = new AudioContext()
      const mic = audio.createMediaStreamDestination()
      const camera = document.createElement('canvas').captureStream()
      return new MediaStream([...mic.stream.getTracks(), ...camera.getTracks()])
    } })
    Object.defineProperty(window, 'AudioWorkletNode', { value: function (audio: AudioContext) {
      const node = audio.createGain()
      sampleRate = audio.sampleRate
      const target = { onmessage: undefined, close: () => { port = undefined } }
      port = target
      Object.defineProperty(node, 'port', { value: target })
      return node
    } })
    Object.defineProperty(window, 'simulateVoice', { value: (amplitude: number, blocks: number) => {
      if (!port?.onmessage) return false
      const frame = Float32Array.from({ length: sampleRate / 10 }, (_, index) => index % 2 ? amplitude : -amplitude)
      for (let index = 0; index < blocks; index++) port?.onmessage?.({ data: frame })
      return true
    } })
  })
  const url = '/candidate.html?token=' + row.session_id
  await page.goto(url)
  await expect(page).toHaveURL(/\/app\/candidate\?token=/)
  await page.getByRole('button', { name: 'Allow camera and microphone' }).click()
  await expect(page.getByText('Could not access the required devices.', { exact: false })).toBeVisible()
  await page.getByRole('button', { name: 'Allow camera and microphone' }).click()
  await expect(page.getByRole('meter')).toBeVisible()
  await page.getByRole('button', { name: 'Play speaker test' }).click()
  await page.getByLabel('I can hear the speaker test').check()
  await page.getByLabel('Full name').fill('Synthetic Voice Candidate')
  const fixture = await request.get(api + '/__fixture/resume.pdf')
  await page.getByLabel('Resume PDF').setInputFiles({ name: 'synthetic-resume.pdf', mimeType: 'application/pdf', buffer: await fixture.body() })
  await page.getByLabel('I consent to camera observations', { exact: false }).check()
  expect((await new AxeBuilder({ page }).analyze()).violations.map(item => item.id)).toEqual([])
  await page.setViewportSize({ width: 390, height: 844 })
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390)
  await page.setViewportSize({ width: 1280, height: 960 })
  const capture = process.env.HIREPILOT_VOICE_FIXTURE_SCREENSHOTS
  if (capture) {
    await mkdir(capture, { recursive: true })
    await page.screenshot({ path: resolve(capture, 'voice-device-check.png'), fullPage: true })
  }
  await page.getByRole('button', { name: 'Start interview' }).click()
  await expect(page.getByRole('heading', { name: /failure isolation/i })).toBeVisible()
  await expect(page.getByRole('heading', { name: 'AI interviewer' })).toBeVisible()
  await expect(page.getByText('Listening · speak when ready', { exact: true })).toBeVisible({ timeout: 5000 })
  await expect(page.getByText(/thinking time/i)).toHaveCount(0)
  await expect(page.getByRole('button')).toHaveCount(1)
  await page.getByRole('button', { name: 'End test', exact: true }).click()
  await expect(page.getByText('Ending now marks the interview incomplete.', { exact: false })).toBeVisible()
  await page.getByRole('button', { name: 'Continue interview' }).click()
  if (capture) await page.screenshot({ path: resolve(capture, 'voice-thinking.png'), fullPage: true })
  await expect(page.getByText('Listening · speak when ready', { exact: true })).toBeVisible({ timeout: 18_000 })
  const feed = (amplitude: number, blocks: number) => page.evaluate(([level, frames]) =>
    (window as unknown as { simulateVoice: (volume: number, count: number) => boolean }).simulateVoice(level, frames), [amplitude, blocks])
  await expect.poll(() => feed(.012, 100)).toBe(true)
  expect(submissions).toBe(0)
  expect(skipped).toBe(0)
  await feed(.05, 4)
  await expect(page.getByText('Recording your answer', { exact: true })).toBeVisible()
  await feed(.004, 90)
  await expect(page.getByText('Pause detected', { exact: true })).toBeVisible()
  await feed(.05, 1)
  await expect(page.getByText('Recording your answer', { exact: true })).toBeVisible()
  await feed(.004, 101)
  await expect(page.getByText('1 saved answer', { exact: true })).toBeVisible()
  expect(submissions).toBe(1)
  await page.evaluate(() => {
    const camera = document.querySelector<HTMLVideoElement>('video[aria-label="Camera preview"]')
    const track = (camera?.srcObject as MediaStream).getVideoTracks()[0]
    track.stop()
    track.dispatchEvent(new Event('ended'))
  })
  await expect(page.getByRole('heading', { name: 'Reconnect interview devices' })).toBeVisible()
  await page.reload()
  await expect(page.getByText('1 saved answer', { exact: true })).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Reconnect interview devices' })).toBeVisible()
  await page.getByRole('button', { name: 'Enter full screen' }).click()
  await page.getByRole('button', { name: 'Allow camera and microphone' }).click()
  await page.getByRole('button', { name: 'Allow camera and microphone' }).click()
  await expect(page.getByText('Listening · speak when ready', { exact: true })).toBeVisible({ timeout: 18_000 })
  await expect.poll(() => feed(.004, 3)).toBe(true)
  await feed(.05, 4)
  await expect(page.getByText('Recording your answer', { exact: true })).toBeVisible()
  await feed(.004, 101)
  await expect(page.getByText('2 saved answers', { exact: true })).toBeVisible()
  expect(submissions).toBe(2)
  await expect(page.getByRole('heading', { name: /incident handling/i })).toBeVisible()
  await expect.poll(() => feed(.012, 105)).toBe(true)
  await expect(page.getByRole('heading', { name: /versioning/i })).toBeVisible()
  expect(skipped).toBe(1)
  expect(submissions).toBe(2)
  for (let remaining = 0; remaining < 2; remaining++) {
    await expect(page.getByText('Listening · speak when ready', { exact: true })).toBeVisible({ timeout: 18_000 })
    await expect.poll(() => feed(.004, 3)).toBe(true)
    await feed(.05, remaining === 0 ? 1200 : 4)
    if (remaining === 0) await expect(page.getByText('3 saved answers', { exact: true })).toBeVisible()
    else await feed(.004, 101)
  }
  await expect(page.getByRole('heading', { name: 'Interview ended' })).toBeVisible()
  expect(submissions).toBe(4)
  const spoken: string[] = await page.evaluate(() => JSON.parse(sessionStorage.getItem('fixture-spoken') ?? '[]'))
  expect(spoken.filter(line => line.includes('HirePilot interview assistant'))).toHaveLength(1)
  await expect(page.getByLabel('Camera preview', { exact: true })).toHaveCount(0)

  const headers = { Authorization: 'Bearer ' + (await registration.json()).access_token }
  const earlyEmail = 'early-voice@example.test'
  const earlyInvite = await request.post(api + '/recruiter/sessions', { headers, data: {
    role_name: 'Synthetic early exit', job_description: 'Design reliable services.', candidate_emails: [earlyEmail],
  } })
  expect(earlyInvite.ok()).toBe(true)
  const [early] = await earlyInvite.json()
  const earlyStart = await request.post(api + '/interview/start', { data: {
    name: 'Synthetic Candidate', email: earlyEmail, resume_text: 'Synthetic engineering resume.',
    session_id: early.session_id, proctor_consent: true,
  } })
  expect(earlyStart.ok()).toBe(true)
  const firstTurn = await earlyStart.json()
  const seed = await request.post(api + '/interview/answer', { data: {
    session_id: early.session_id, turn_id: firstTurn.turn_id, answer_text: 'This is a synthetic saved answer.',
  } })
  expect(seed.ok()).toBe(true)
  await page.goto('/app/candidate?token=' + early.session_id)
  await expect(page.getByText('1 saved answer', { exact: true })).toBeVisible()
  await page.getByRole('button', { name: 'Enter full screen' }).click()
  await page.evaluate(() => document.exitFullscreen())
  await expect(page.getByText('It was marked incomplete', { exact: false })).toBeVisible()
  const reports = await request.get(api + '/recruiter/sessions', { headers })
  const incomplete = (await reports.json()).find((item: { session_id: string }) => item.session_id === early.session_id)
  expect(incomplete).toMatchObject({ status: 'INCOMPLETE', final_score: '8.0/10', proctor_flags: ['LEFT_FULLSCREEN'] })
  await context.close()
  await stop()
})

test('real browser, offline providers, FastAPI, PostgreSQL and Redis sustain recruiter-to-report flow', async ({ browser, request }) => {
  await start()
  await mkdir(screenshots, { recursive: true })
  const recruiter = await browser.newPage({ viewport: { width: 1440, height: 960 }, reducedMotion: 'reduce' })
  const email = 'recruiter@example.test'
  const applicant = 'candidate@example.test'
  const password = randomUUID()
  await recruiter.goto('/app/register')
  await recruiter.getByLabel('Work email').fill(email)
  await recruiter.getByLabel('Password').fill(password)
  await recruiter.getByRole('button', { name: 'Create account' }).click()
  await expect(recruiter.getByRole('heading', { name: 'Interview overview' })).toBeVisible()
  await recruiter.getByRole('button', { name: 'Sign out' }).click()
  await recruiter.getByLabel('Work email').fill(email)
  await recruiter.getByLabel('Password').fill(password)
  const login = recruiter.waitForResponse((response) => response.url().endsWith('/api/auth/login'))
  await recruiter.getByRole('button', { name: 'Sign in' }).click()
  const headers = { Authorization: 'Bearer ' + (await (await login).json()).access_token }
  await recruiter.getByRole('link', { name: 'New invitation', exact: true }).first().click()
  await recruiter.getByLabel('Role title').fill('Synthetic software engineer')
  await recruiter.getByLabel('Job description').fill('Synthetic service reliability role.')
  await recruiter.getByLabel('Candidate emails').fill(applicant)
  const created = recruiter.waitForResponse((reply) =>
    reply.url().endsWith('/api/recruiter/sessions') && reply.request().method() === 'POST')
  await recruiter.getByRole('button', { name: 'Create invitations' }).click()
  const createdResponse = await created
  expect(createdResponse.status()).toBe(200)
  const [invite] = await createdResponse.json()
  expect(invite.email_status).toBe('queued')
  const replay = await request.post(api + '/recruiter/sessions', { headers, data: {
    role_name: invite.role_name, job_description: invite.job_description, candidate_emails: [applicant],
  } })
  expect((await replay.json())[0].session_id).toBe(invite.session_id)
  const other = await request.post(api + '/auth/register', { data: { email: 'other@example.test', password } })
  const isolated = await request.get(api + '/recruiter/sessions', {
    headers: { Authorization: 'Bearer ' + (await other.json()).access_token },
  })
  expect(await isolated.json()).toEqual([])
  const cors = await request.fetch(api + '/recruiter/sessions', { method: 'OPTIONS', headers: {
    Origin: 'https://unrelated.example.test', 'Access-Control-Request-Method': 'GET',
    'Access-Control-Request-Headers': 'authorization',
  } })
  expect(cors.headers()['access-control-allow-origin']).toBeUndefined()
  const expired = await request.post(api + '/recruiter/sessions', { headers, data: {
    role_name: 'Expired fixture', job_description: 'Synthetic.', candidate_emails: ['expired@example.test'],
  } })
  const [expiredInvite] = await expired.json()
  server?.stdin.write('expire-invite ' + expiredInvite.session_id + '\n')
  await expect.poll(async () => (await request.get(api + '/session/' + expiredInvite.session_id)).status()).toBe(410)

  const fixture = (await request.get(api + '/__fixture/resume.pdf'))
  expect(fixture.ok()).toBe(true)
  const pdf = { name: 'synthetic-resume.pdf', mimeType: 'application/pdf', buffer: await fixture.body() }
  const candidate = await browser.newPage({ viewport: { width: 768, height: 900 }, reducedMotion: 'reduce' })
  await candidate.addInitScript(() => {
    let microphoneRequests = 0
    Object.defineProperty(navigator.mediaDevices, 'getUserMedia', {
      value: (constraints: MediaStreamConstraints) => constraints.video || microphoneRequests++ === 0
        ? Promise.reject(new DOMException('Fixture privacy setting', 'NotAllowedError'))
        : Promise.resolve({ getTracks: () => [{ stop: () => undefined }] }),
    })
    class Recording {
      static isTypeSupported() { return true }
      mimeType = 'audio/webm'
      state = 'inactive'
      ondataavailable?: (event: { data: Blob }) => void
      onstop?: () => void
      start() { this.state = 'recording' }
      stop() {
        this.state = 'inactive'
        this.ondataavailable?.({ data: new Blob(['fixture voice'], { type: this.mimeType }) })
        this.onstop?.()
      }
    }
    Object.defineProperty(window, 'MediaRecorder', { value: Recording })
  })
  const link = '/app/candidate?token=' + invite.session_id
  await candidate.goto(link)
  await expect(candidate.getByRole('heading', { name: 'Interview for Synthetic software engineer' })).toBeVisible()
  await candidate.getByLabel('Full name').fill('Synthetic Candidate')
  await candidate.getByLabel('Resume PDF').setInputFiles({ ...pdf, buffer: Buffer.from('%PDF-not-readable') })
  await candidate.getByRole('button', { name: 'Start interview' }).click()
  await expect(candidate.getByRole('alert')).toBeVisible()
  await candidate.getByLabel('Resume PDF').setInputFiles(pdf)
  await candidate.getByRole('checkbox', { name: 'Allow optional camera observations.', exact: false }).check()
  await candidate.getByRole('button', { name: 'Start interview' }).click()
  const question = (text: string) => expect(candidate.getByRole('heading', { name: text, exact: true })).toBeVisible()
  await question('Question: Idempotency?')
  await candidate.getByRole('button', { name: 'Enable camera' }).click()
  await expect(candidate.getByText('Camera access is unavailable.', { exact: false })).toBeVisible()
  await candidate.getByRole('button', { name: 'Withdraw camera consent' }).click()
  await expect(candidate.getByRole('button', { name: 'Withdraw camera consent' })).toHaveCount(0)
  const progress = async () => (await request.get(api + '/session/' + invite.session_id + '/resume')).json()
  const started = await progress()
  expect(started.proctor_consent).toBe(false)
  expect(started).not.toHaveProperty('evaluation')
  expect(started).not.toHaveProperty('job_description')
  expect((await request.get(api + '/session/' + expiredInvite.session_id + '/audio/' + started.turn_id)).status()).toBe(404)
  await candidate.getByRole('button', { name: 'Load question audio' }).click()
  await expect(candidate.locator('audio')).toBeVisible()
  await candidate.locator('audio').evaluate(async (element: HTMLAudioElement) => {
    await element.play()
  })
  await expect.poll(() => candidate.locator('audio').evaluate((element: HTMLAudioElement) => element.currentTime)).toBeGreaterThan(0)
  await candidate.screenshot({ path: resolve(screenshots, 'candidate-tablet.png'), animations: 'disabled', fullPage: true })

  const payload = { session_id: invite.session_id, turn_id: started.turn_id, answer_text: 'Request one follow-up.' }
  await candidate.route('**/api/interview/answer', async (route) => {
    const committed = await route.fetch()
    expect(committed.status()).toBe(200)
    await route.abort('connectionreset')
  }, { times: 1 })
  const submit = async (answer: string) => {
    await candidate.getByLabel('Your answer').fill(answer)
    await candidate.getByRole('button', { name: 'Submit text answer' }).click()
  }
  await submit(payload.answer_text)
  await question('Follow-up: Idempotency?')
  const duplicate = await request.post(api + '/interview/answer', { data: payload })
  expect(duplicate.status()).toBe(200)
  expect((await progress()).completed_turns).toHaveLength(1)
  await candidate.context().setOffline(true)
  await stop()
  await start(true)
  await candidate.context().setOffline(false)
  await candidate.reload()
  await question('Follow-up: Idempotency?')
  expect((await progress()).expires_at).toBe(started.expires_at)
  await candidate.getByRole('button', { name: 'Load question audio' }).click()
  await expect(candidate.locator('audio')).toBeVisible()
  await candidate.getByRole('button', { name: 'Record answer' }).click()
  await expect(candidate.getByText('Microphone access is unavailable.', { exact: false })).toBeVisible()
  await candidate.getByRole('button', { name: 'Record answer' }).click()
  await candidate.getByRole('button', { name: 'Stop recording' }).click()
  await candidate.getByRole('button', { name: 'Submit recording' }).click()
  await question('Question: Transactions?')
  for (const next of ['Recovery', 'Isolation', 'Observability']) {
    await submit('Synthetic typed answer.')
    await question('Question: ' + next + '?')
    await expect(candidate.getByRole('heading', { name: 'Question: ' + next + '?' })).toBeFocused()
    await expect(candidate.getByRole('button', { name: 'Load question audio' })).toHaveCount(1)
  }
  await candidate.getByRole('button', { name: 'Load question audio' }).click()
  await expect(candidate.getByText('Audio is unavailable.', { exact: false })).toBeVisible()
  await submit('Synthetic final answer.')
  await expect(candidate.getByRole('heading', { name: 'Interview ended' })).toBeVisible()

  const own = await request.get(api + '/recruiter/sessions', { headers })
  const report = (await own.json()).find((item: { session_id: string }) => item.session_id === invite.session_id)
  expect(report.status).toBe('COMPLETED')
  expect(report.final_score).toBe('8.0/10')
  expect(report.transcript).toHaveLength(6)
  expect(report.transcript[1].parent_turn_id).toBe(started.turn_id)
  expect(report.transcript[1].answer).toBe('Synthetic spoken answer.')
  expect(report.email_status).toBe('queued')
  await recruiter.goto('/app/interviews')
  await recruiter.getByRole('link', { name: 'View report for Synthetic Candidate' }).click()
  await expect(recruiter.getByText('Synthetic spoken answer.', { exact: true })).toBeVisible()
  await recruiter.screenshot({ path: resolve(screenshots, 'recruiter-report.png'), animations: 'disabled', fullPage: true })

  async function fixtureInvite(roleName: string, description: string, candidateEmail: string) {
    const response = await request.post(api + '/recruiter/sessions', { headers, data: {
      role_name: roleName, job_description: description, candidate_emails: [candidateEmail],
    } })
    expect(response.status()).toBe(200)
    const [item] = await response.json()
    return item.session_id as string
  }
  const outageEmail = 'unavailable@example.test'
  const outage = await fixtureInvite('Unavailable provider', 'Trigger fixture provider outage.', outageEmail)
  const failedStart = await request.post(api + '/interview/start', { data: {
    session_id: outage, email: outageEmail, name: 'Synthetic Candidate', resume_text: 'Synthetic resume.',
  } })
  expect(failedStart.status()).toBe(503)
  expect((await (await request.get(api + '/session/' + outage)).json()).status).toBe('ready')

  const lastEmail = 'deadline@example.test'
  const short = await fixtureInvite('Short deadline', 'Synthetic deadline fixture.', lastEmail)
  const shortStart = await request.post(api + '/interview/start', { data: {
    session_id: short, email: lastEmail, name: 'Synthetic Candidate', resume_text: 'Synthetic resume.',
  } })
  expect(shortStart.status()).toBe(200)
  const shortTurn = (await shortStart.json()).turn_id
  server?.stdin.write('short-deadline ' + short + '\n')
  await expect.poll(async () => (await (await request.get(api + '/session/' + short + '/resume')).json()).remaining_seconds)
    .toBeLessThanOrEqual(4)
  const during = await request.post(api + '/interview/answer', { data: {
    session_id: short, turn_id: shortTurn, answer_text: 'Synthetic slow answer.',
  } })
  expect(await during.json()).toMatchObject({ status: 'terminated', reason: 'timeout', answered_turn_id: shortTurn })
  const deadlineReport = (await (await request.get(api + '/recruiter/sessions', { headers })).json())
    .find((item: { session_id: string }) => item.session_id === short)
  expect(deadlineReport.status).toBe('INCOMPLETE')
  expect(deadlineReport.transcript).toHaveLength(1)
  expect(deadlineReport.transcript[0].answer).toBe('Synthetic slow answer.')

  const legacy = await browser.newPage()
  await legacy.addInitScript((authorization) => localStorage.setItem('hirepilot_token', authorization.slice(7)), headers.Authorization)
  const legacyRead = legacy.waitForResponse((response) => response.url().endsWith('/recruiter/sessions'))
  await legacy.goto('/recruiter.html')
  expect((await legacyRead).status()).toBe(200)
  await expect(legacy.locator('#sessions-body').getByText(applicant)).toBeVisible()
  const legacyInvite = legacy.waitForResponse((response) => response.url().endsWith('/session/' + expiredInvite.session_id + '/resume'))
  await legacy.goto('/candidate.html?token=' + expiredInvite.session_id)
  expect((await legacyInvite).status()).toBe(410)
  await legacy.close()
  await candidate.close()
  await recruiter.close()
})

test('recruiter manages a job and completes a snapshot-backed interview with offline providers', async ({ browser, request }) => {
  await stop()
  await start()
  const page = await browser.newPage({ viewport: { width: 1280, height: 850 }, reducedMotion: 'reduce' })
  const email = 'jobs-recruiter@example.test'
  const applicant = 'job-candidate@example.test'
  await page.goto('/app/register')
  await page.getByLabel('Work email').fill(email)
  await page.getByLabel('Password').fill(randomUUID())
  await page.getByRole('button', { name: 'Create account' }).click()
  await page.getByRole('link', { name: 'Jobs', exact: true }).click()
  await expect(page.getByText('No jobs yet')).toBeVisible()
  await page.getByRole('link', { name: 'Create job' }).click()
  await page.getByLabel('Job title').fill('Platform Reliability Engineer')
  await page.getByLabel('Department').fill('Engineering')
  await page.getByLabel('Location').fill('Example City')
  await page.getByLabel('Experience requirements').fill('Experience maintaining Python services')
  await page.getByLabel('Job description').fill('Design, test, and operate reliable Python services.')
  await page.getByLabel('Required technical skills').fill('Python\nPostgreSQL')
  await page.getByLabel('Interview competencies').fill('Idempotency')
  await page.getByLabel('Duration in minutes').fill('25')
  await page.getByRole('button', { name: 'Save job' }).click()
  await expect(page.getByRole('heading', { name: 'Platform Reliability Engineer' })).toBeVisible()
  await expect(page.getByRole('status').filter({ hasText: 'Job saved.' })).toBeVisible()
  const detail = page.url()
  await page.getByRole('button', { name: 'Activate job' }).click()
  await page.getByRole('link', { name: 'Invite candidates' }).click()
  await expect(page.getByLabel('Role title')).toHaveValue('Platform Reliability Engineer')
  await page.getByLabel('Candidate emails').fill(applicant)
  const created = page.waitForResponse(response => /\/jobs\/[^/]+\/invitations$/.test(response.url()) && response.request().method() === 'POST')
  await page.getByRole('button', { name: 'Create invitations' }).click()
  const invitation = await created
  expect(invitation.status()).toBe(200)
  const [row] = await invitation.json()

  await page.getByRole('link', { name: 'Return to job' }).click()
  await page.getByRole('link', { name: 'Edit job' }).click()
  await page.getByLabel('Duration in minutes').fill('45')
  await page.getByRole('button', { name: 'Save job' }).click()
  await expect(page.getByText('45 minutes', { exact: true })).toBeVisible()
  const startResponse = await request.post(api + '/interview/start', { data: {
    session_id: row.session_id, email: applicant, name: 'Synthetic Candidate', resume_text: 'Synthetic Python experience.',
  } })
  expect(startResponse.status()).toBe(200)
  const clock = await startResponse.json()
  expect(clock.remaining_seconds).toBeGreaterThan(1490)
  expect(clock.remaining_seconds).toBeLessThanOrEqual(1500)
  const candidate = await browser.newPage({ viewport: { width: 760, height: 850 }, reducedMotion: 'reduce' })
  await candidate.goto('/app/candidate?token=' + row.session_id)
  await expect(candidate.getByRole('heading', { name: 'Question: Idempotency?' })).toBeVisible()
  await candidate.getByLabel('Your answer').fill('Persist a unique key and atomically reuse the original result.')
  await candidate.getByRole('button', { name: 'Submit text answer' }).click()
  await expect(candidate.getByRole('heading', { name: 'Interview ended' })).toBeVisible()

  await page.goto(detail)
  const completed = page.getByText('Completed', { exact: true }).locator('..')
  await expect(completed.locator('dd')).toHaveText('1')
  const jobScreenshots = process.env.HIREPILOT_JOB_FIXTURE_SCREENSHOTS
    ? resolve(process.env.HIREPILOT_JOB_FIXTURE_SCREENSHOTS) : resolve(root, 'docs', 'phase9a-screenshots')
  await mkdir(jobScreenshots, { recursive: true })
  await page.screenshot({ path: resolve(jobScreenshots, 'job-detail.png'), fullPage: true, animations: 'disabled' })
  await page.getByRole('link', { name: 'All jobs' }).click()
  await page.getByLabel('Search jobs').fill('Platform')
  await page.getByLabel('Status', { exact: true }).selectOption('active')
  await expect(page.getByRole('link', { name: 'Platform Reliability Engineer' })).toBeVisible()
  await page.setViewportSize({ width: 390, height: 844 })
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390)
  await page.screenshot({ path: resolve(jobScreenshots, 'jobs-mobile.png'), fullPage: true, animations: 'disabled' })
  await page.getByRole('link', { name: 'Platform Reliability Engineer' }).click()
  await page.getByRole('button', { name: 'Close job' }).click()
  await expect(page.getByRole('link', { name: 'Invite candidates' })).toHaveCount(0)
  await page.getByRole('button', { name: 'Archive job' }).click()
  await expect(page.getByText('Archived', { exact: true })).toBeVisible()
  await candidate.close()
  await page.close()
})

test('candidate profile links a job, completes a mocked interview, and opens its report', async ({ browser, request }) => {
  await stop()
  await start()
  const email = 'profiles-recruiter@example.test'
  const credentials = { email, password: randomUUID() }
  expect((await request.post(api + '/auth/register', { data: credentials })).status()).toBe(200)
  const login = await request.post(api + '/auth/login', { data: credentials })
  expect(login.status()).toBe(200)
  const token = (await login.json()).access_token
  const headers = { Authorization: 'Bearer ' + token }
  const job = await request.post(api + '/recruiter/jobs', { headers, data: {
    title: 'Synthetic QA Engineer', description: 'Validate recovery behavior.', employment_type: 'full_time',
    work_arrangement: 'remote', competencies: ['Idempotency'], difficulty: 'intermediate', duration_minutes: 25,
  } })
  expect(job.status()).toBe(201)
  const draft = await job.json()
  expect((await request.post(api + `/recruiter/jobs/${draft.id}/status`, { headers,
    data: { version: draft.version, status: 'active' } })).status()).toBe(200)

  const recruiter = await browser.newPage({ viewport: { width: 1180, height: 850 } })
  await recruiter.addInitScript(value => sessionStorage.setItem('hirepilot.recruiter.session', value), token)
  await recruiter.goto('/app/candidates')
  await recruiter.getByRole('link', { name: 'Add candidate' }).click()
  await recruiter.getByLabel('Full name').fill('Synthetic Applicant')
  await recruiter.getByLabel('Email', { exact: true }).fill('profiles-candidate@example.test')
  await recruiter.getByLabel('Current role').fill('QA Analyst')
  await recruiter.getByLabel('Technical skills').fill('Python\nService testing')
  await recruiter.getByRole('button', { name: 'Save candidate' }).click()
  await expect(recruiter.getByRole('heading', { name: 'Synthetic Applicant' })).toBeVisible()
  const profileUrl = recruiter.url()
  await recruiter.getByLabel('Job', { exact: true }).selectOption({ label: 'Synthetic QA Engineer' })
  await recruiter.getByLabel('Application source').selectOption('referral')
  await recruiter.getByRole('button', { name: 'Link to job' }).click()
  await recruiter.getByRole('link', { name: 'Invite candidate', exact: true }).click()
  const sent = recruiter.waitForResponse(response => /\/jobs\/[^/]+\/invitations$/.test(response.url()) && response.request().method() === 'POST')
  await recruiter.getByRole('button', { name: 'Create invitations' }).click()
  const invitation = await sent
  expect(invitation.status()).toBe(200)
  const [row] = await invitation.json()
  const kickoff = await request.post(api + '/interview/start', { data: { session_id: row.session_id,
    name: 'Synthetic Applicant', email: 'profiles-candidate@example.test', resume_text: 'Synthetic test experience.' } })
  expect(kickoff.status()).toBe(200)
  const candidate = await browser.newPage()
  await candidate.goto('/app/candidate?token=' + row.session_id)
  await expect(candidate.getByRole('heading', { name: 'Question: Idempotency?' })).toBeVisible()
  await candidate.getByLabel('Your answer').fill('Persist an idempotency record atomically with the result.')
  await candidate.getByRole('button', { name: 'Submit text answer' }).click()
  await expect(candidate.getByRole('heading', { name: 'Interview ended' })).toBeVisible()
  await candidate.close()
  await recruiter.goto(profileUrl)
  await expect(recruiter.getByRole('definition').filter({ hasText: /^Interview completed$/ })).toBeVisible()
  await expect(recruiter.getByText('Pending recruiter review')).toBeVisible()
  await recruiter.getByLabel('Recruitment status').selectOption('under_review')
  await recruiter.getByRole('button', { name: 'Save status' }).click()
  await expect(recruiter.getByText('Recruitment status updated.')).toBeVisible()
  await recruiter.getByRole('link', { name: 'View report' }).click()
  await expect(recruiter.getByText('Persist an idempotency record atomically with the result.')).toBeVisible()
  await recruiter.close()
})

test('recruiter notes, tags, and shortlisting persist in the real activity timeline', async ({ browser, request }) => {
  await stop()
  await start()
  const registration = await request.post(api + '/auth/register', { data: { email: 'reviewer@example.test', password: randomUUID() } })
  expect(registration.status()).toBe(200)
  const token = (await registration.json()).access_token
  const headers = { Authorization: 'Bearer ' + token }
  const person = await request.post(api + '/recruiter/candidates', { headers,
    data: { full_name: 'Synthetic Review Candidate', email: 'review-candidate@example.test' } })
  expect(person.status()).toBe(201)
  const { id: candidate } = await person.json()
  const created = await request.post(api + '/recruiter/jobs', { headers, data: {
    title: 'Synthetic Review Job', description: 'Review engineering experience.', employment_type: 'full_time',
    work_arrangement: 'remote', competencies: ['Idempotency'], difficulty: 'intermediate', duration_minutes: 25,
  } })
  expect(created.status()).toBe(201)
  const { id: job, version } = await created.json()
  expect((await request.post(api + `/recruiter/jobs/${job}/status`, { headers, data: { status: 'active', version } })).status()).toBe(200)
  const invitation = await request.post(api + `/recruiter/jobs/${job}/invitations`, { headers,
    data: { candidate_id: candidate } })
  expect(invitation.status()).toBe(200)
  const [session] = await invitation.json()

  const page = await browser.newPage()
  await page.addInitScript(value => sessionStorage.setItem('hirepilot.recruiter.session', value), token)
  await page.goto(`/app/candidates/${candidate}`)
  const notes = page.getByRole('heading', { name: 'Recruiter notes' }).locator('..')
  await notes.getByLabel('Note scope').selectOption({ label: 'Synthetic Review Job' })
  const note = '<img src=x onerror="alert(1)"> Synthetic reviewer text'
  await page.getByLabel('Note text').fill(note)
  await page.getByRole('button', { name: 'Add note' }).click()
  await expect(notes.getByText(note, { exact: true })).toBeVisible()
  await expect(notes.locator('img')).toHaveCount(0)
  await page.getByLabel('Tag name').fill('Portfolio reviewed')
  await page.getByRole('button', { name: 'Create tag' }).click()
  await page.getByRole('button', { name: 'Assign Portfolio reviewed' }).click()
  await expect(page.getByRole('button', { name: 'Remove Portfolio reviewed' })).toBeVisible()
  await page.getByLabel('Recruitment status').selectOption('under_review')
  await page.getByRole('button', { name: 'Save status' }).click()
  await expect(page.getByText('Recruitment status updated.')).toBeVisible()
  await page.getByLabel('Recruitment status').selectOption('shortlisted')
  await page.getByLabel('Decision reason').fill('Portfolio demonstrates relevant work.')
  await page.getByRole('button', { name: 'Save status' }).click()
  await page.getByRole('dialog', { name: 'Confirm recruitment decision' }).getByRole('button', { name: 'Confirm decision' }).click()
  await expect(page.getByText('Shortlisted', { exact: true }).first()).toBeVisible()
  await page.reload()
  const timeline = page.getByRole('heading', { name: 'Application activity' }).locator('..')
  for (const text of ['Shortlisted', 'Tag assigned', 'Note created', 'Invited', 'Application created', 'Candidate created']) {
    await expect(timeline.getByText(text, { exact: true })).toBeVisible()
  }
  await expect(timeline.getByText('Portfolio demonstrates relevant work.')).toBeVisible()
  const publicResponse = await request.get(api + '/session/' + session.session_id)
  expect(publicResponse.status()).toBe(200)
  expect(await publicResponse.text()).not.toMatch(/Synthetic reviewer text|Portfolio reviewed|Portfolio demonstrates|shortlisted/)
  await page.goto(`/app/jobs/${job}`)
  await page.getByLabel('Shortlisted only').check()
  await expect(page.getByRole('link', { name: 'Synthetic Review Candidate' })).toBeVisible()
  await page.close()
})

test('recruitment dashboard and manual comparison use isolated persisted interviews', async ({ browser, request }) => {
  await stop()
  await start()
  const signup = await request.post(api + '/auth/register', { data: { email: 'analytics@example.test', password: randomUUID() } })
  expect(signup.status()).toBe(200)
  const token = (await signup.json()).access_token
  const headers = { Authorization: 'Bearer ' + token }
  const jobResponse = await request.post(api + '/recruiter/jobs', { headers, data: {
    title: 'Synthetic Comparison Engineer', description: 'Test reliable retries.', employment_type: 'full_time',
    work_arrangement: 'remote', competencies: ['Idempotency'], difficulty: 'intermediate', duration_minutes: 25,
  } })
  expect(jobResponse.status()).toBe(201)
  const { id: job, version } = await jobResponse.json()
  expect((await request.post(api + `/recruiter/jobs/${job}/status`, { headers, data: { status: 'active', version } })).status()).toBe(200)
  for (const [name, email] of [['Synthetic Assessed', 'assessed@example.test'], ['Synthetic Pending', 'pending@example.test']]) {
    const response = await request.post(api + '/recruiter/candidates', { headers, data: { full_name: name, email } })
    expect(response.status()).toBe(201)
    const { id } = await response.json()
    expect((await request.post(api + `/recruiter/candidates/${id}/applications`, { headers, data: { job_id: job } })).status()).toBe(200)
    if (name === 'Synthetic Assessed') {
      const invite = await request.post(api + `/recruiter/jobs/${job}/invitations`, { headers, data: { candidate_id: id } })
      expect(invite.status()).toBe(200)
      const [item] = await invite.json()
      const started = await request.post(api + '/interview/start', { data: { session_id: item.session_id, name, email, resume_text: 'Synthetic test experience.' } })
      expect(started.status()).toBe(200)
      const { turn_id } = await started.json()
      const submitted = await request.post(api + '/interview/answer', { data: { session_id: item.session_id, turn_id,
        answer_text: 'Store results alongside a unique request identifier.' } })
      expect(submitted.status()).toBe(200)
    }
  }
  const page = await browser.newPage({ viewport: { width: 1120, height: 850 } })
  await page.addInitScript(value => sessionStorage.setItem('hirepilot.recruiter.session', value), token)
  await page.goto('/app/')
  const metrics = page.getByRole('region', { name: 'Recruitment analytics' })
  await expect(metrics.getByText('100.0%')).toBeVisible()
  await expect(metrics.getByText('Unique profiles')).toBeVisible()
  await expect(metrics.getByText('Recorded interview completions')).toBeVisible()
  await metrics.getByRole('link', { name: 'Synthetic Comparison Engineer' }).click()
  await page.getByRole('link', { name: 'Compare candidates' }).click()
  await page.getByRole('checkbox', { name: 'Synthetic Assessed' }).check()
  await page.getByRole('checkbox', { name: 'Synthetic Pending' }).check()
  const picker = page.getByLabel('Interview attempt for Synthetic Assessed')
  await expect(picker).toHaveValue('')
  await expect(picker.locator('option')).toHaveCount(2)
  await picker.selectOption({ index: 1 })
  await page.getByRole('button', { name: 'Compare selected (2)' }).click()
  await expect(page.getByRole('columnheader', { name: 'Synthetic Assessed' })).toBeVisible()
  await expect(page.getByText('Overall 8/10')).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Compatibility and coverage' })).toBeVisible()
  await page.getByText('Idempotency · 8/10', { exact: true }).click()
  await expect(page.getByText('Store results alongside a unique request identifier.')).toBeVisible()
  await page.setViewportSize({ width: 390, height: 844 })
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390)
  const comparison = page.getByRole('region', { name: 'Scrollable candidate comparison' })
  await comparison.focus()
  await expect(comparison).toBeFocused()
  await page.getByRole('link', { name: 'View full report' }).click()
  await expect(page.getByRole('heading', { name: 'Synthetic Assessed' })).toBeVisible()
  await page.close()
})

test('Phase 9E complete recruitment workflow, accessibility and viewport checks', async ({ browser, request }) => {
  test.setTimeout(180_000)
  await stop()
  await start()
  const screen = process.env.HIREPILOT_POLISH_FIXTURE_SCREENSHOTS
    ? resolve(process.env.HIREPILOT_POLISH_FIXTURE_SCREENSHOTS) : resolve(root, 'docs', 'phase9e-screenshots')
  await mkdir(screen, { recursive: true })
  const recruiterContext = await browser.newContext({ viewport: { width: 1440, height: 900 }, reducedMotion: 'reduce' })
  const recruiter = await recruiterContext.newPage()
  const email = 'workflow-recruiter@example.test'
  const password = randomUUID()

  async function audit(page: Page, label: string) {
    const result = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa']).analyze()
    expect(result.violations.map(item => ({ id: item.id, targets: item.nodes.map(node => node.target) })), label).toEqual([])
  }

  async function capture(page: Page, file: string, width = 1440) {
    for (const viewport of [320, 375, 768, 1024, 1440]) {
      await page.setViewportSize({ width: viewport, height: 900 })
      const layout = await page.evaluate(() => ({ width: document.documentElement.scrollWidth, outside:
        [...document.querySelectorAll('main *')].filter(node => node.getBoundingClientRect().right > innerWidth)
          .slice(0, 6).map(node => [node.tagName, node.className]) }))
      expect(layout.width, `${file} at ${viewport}: ${JSON.stringify(layout.outside)}`).toBeLessThanOrEqual(viewport)
    }
    await page.setViewportSize({ width, height: 900 })
    await audit(page, file)
    if (file !== 'candidate-interview') await page.getByRole('main').focus()
    await page.screenshot({ path: resolve(screen, `${file}.png`), animations: 'disabled',
      fullPage: ['dashboard', 'candidate-details', 'comparison'].includes(file) })
  }

  await recruiter.goto('/app/register')
  await expect(recruiter.getByRole('heading', { name: 'Create a recruiter account' })).toBeVisible()
  await audit(recruiter, 'registration')
  await recruiter.getByLabel('Work email').fill(email)
  await recruiter.getByLabel('Password').fill(password)
  await recruiter.getByRole('button', { name: 'Create account' }).click()
  await recruiter.getByRole('button', { name: 'Sign out' }).click()
  await expect(recruiter.getByRole('heading', { name: 'Sign in to HirePilot' })).toBeVisible()
  await audit(recruiter, 'login')
  await recruiter.getByLabel('Work email').fill(email)
  await recruiter.getByLabel('Password').fill(password)
  const loggedIn = recruiter.waitForResponse(response => response.url().endsWith('/api/auth/login'))
  await recruiter.getByRole('button', { name: 'Sign in' }).click()
  const headers = { Authorization: 'Bearer ' + (await (await loggedIn).json()).access_token }
  await recruiter.getByRole('link', { name: 'Jobs', exact: true }).click()
  await recruiter.getByRole('link', { name: 'Create job' }).click()
  await expect(recruiter.getByLabel('Job title')).toBeVisible()
  await audit(recruiter, 'job creation')
  await recruiter.getByLabel('Job title').fill('Synthetic Platform Engineer')
  await recruiter.getByLabel('Department').fill('Engineering')
  await recruiter.getByLabel('Job description').fill('Evaluate reliability and idempotency in a synthetic technical interview.')
  await recruiter.getByLabel('Interview competencies').fill('Idempotency')
  await recruiter.getByRole('button', { name: 'Save job' }).click()
  await recruiter.getByRole('button', { name: 'Activate job' }).click()
  await expect(recruiter.getByRole('link', { name: 'Invite candidates' })).toBeVisible()
  const jobUrl = recruiter.url()
  const jobId = new URL(jobUrl).pathname.split('/').at(-1)
  await recruiter.getByRole('link', { name: 'All jobs' }).click()
  await expect(recruiter.getByRole('link', { name: 'Synthetic Platform Engineer' })).toBeVisible()
  await capture(recruiter, 'jobs')

  await recruiter.getByRole('link', { name: 'Candidates', exact: true }).click()
  await recruiter.getByRole('link', { name: 'Add candidate' }).click()
  await expect(recruiter.getByLabel('Full name')).toBeVisible()
  await audit(recruiter, 'candidate creation')
  await recruiter.getByLabel('Full name').fill('Taylor Example')
  await recruiter.getByLabel('Email', { exact: true }).fill('workflow-candidate@example.test')
  await recruiter.getByLabel('Current role').fill('Platform Engineer')
  await recruiter.getByLabel('Technical skills').fill('Reliable APIs\nDatabase transactions')
  await recruiter.getByRole('button', { name: 'Save candidate' }).click()
  await expect(recruiter.getByRole('heading', { name: 'Taylor Example' })).toBeVisible()
  const profile = recruiter.url()
  const candidateId = new URL(profile).pathname.split('/').at(-1)
  await recruiter.getByLabel('Job', { exact: true }).selectOption({ label: 'Synthetic Platform Engineer' })
  await recruiter.getByRole('button', { name: 'Link to job' }).click()
  await recruiter.getByRole('link', { name: 'Invite candidate', exact: true }).click()
  await expect(recruiter.getByRole('button', { name: 'Create invitations' })).toBeVisible()
  await audit(recruiter, 'invitation form')
  const created = recruiter.waitForResponse(response => /\/jobs\/[^/]+\/invitations$/.test(response.url()) && response.request().method() === 'POST')
  await recruiter.getByRole('button', { name: 'Create invitations' }).click()
  const invitation = await created
  expect(invitation.status()).toBe(200)
  const [row] = await invitation.json()

  const candidateContext = await browser.newContext({ viewport: { width: 375, height: 900 }, reducedMotion: 'reduce' })
  const candidate = await candidateContext.newPage()
  const link = '/app/candidate?token=' + row.session_id
  await candidate.goto(link)
  await expect(candidate.getByRole('heading', { name: 'Interview for Synthetic Platform Engineer' })).toBeVisible()
  await audit(candidate, 'candidate preflight')
  const fixture = await request.get(api + '/__fixture/resume.pdf')
  await candidate.getByLabel('Full name').fill('Taylor Example')
  await candidate.getByLabel('Resume PDF').setInputFiles({ name: 'synthetic-resume.pdf', mimeType: 'application/pdf', buffer: await fixture.body() })
  await candidate.getByRole('button', { name: 'Start interview' }).click()
  await expect(candidate.getByRole('heading', { name: 'Question: Idempotency?' })).toBeVisible()
  const savedDeadline = (await (await request.get(api + '/session/' + row.session_id + '/resume')).json()).expires_at
  await candidate.reload()
  await expect(candidate.getByRole('heading', { name: 'Question: Idempotency?' })).toBeVisible()
  expect((await (await request.get(api + '/session/' + row.session_id + '/resume')).json()).expires_at).toBe(savedDeadline)
  await candidate.getByRole('button', { name: 'End interview', exact: true }).click()
  const dialog = candidate.getByRole('dialog', { name: 'End this interview?' })
  await expect(dialog.getByRole('button', { name: 'Continue interview' })).toBeFocused()
  await candidate.keyboard.press('Escape')
  await expect(candidate.getByRole('button', { name: 'End interview', exact: true })).toBeFocused()
  await capture(candidate, 'candidate-interview', 375)
  const answer = 'Persist a unique request key in the same transaction as the result.'
  await candidate.getByLabel('Your answer').fill(answer)
  await candidate.getByRole('button', { name: 'Submit text answer' }).click()
  await expect(candidate.getByRole('heading', { name: 'Interview ended' })).toBeVisible()
  await candidateContext.close()

  await recruiter.goto(profile)
  await recruiter.getByRole('link', { name: 'View report' }).click()
  await expect(recruiter.getByText(answer)).toBeVisible()
  const reportUrl = recruiter.url()
  const reference = new URL(reportUrl).pathname.split('/').at(-1)
  await capture(recruiter, 'report')
  await recruiter.goto(profile)
  await recruiter.getByLabel('Note text').fill('Synthetic review note for the persisted interview.')
  await recruiter.getByRole('button', { name: 'Add note' }).click()
  await expect(recruiter.getByText('Note added.')).toBeVisible()
  await recruiter.getByLabel('Tag name').fill('Portfolio reviewed')
  await recruiter.getByRole('button', { name: 'Create tag' }).click()
  await recruiter.getByRole('button', { name: 'Assign Portfolio reviewed' }).click()
  await expect(recruiter.getByRole('button', { name: 'Remove Portfolio reviewed' })).toBeVisible()
  await recruiter.getByLabel('Recruitment status').selectOption('under_review')
  await recruiter.getByRole('button', { name: 'Save status' }).click()
  await expect(recruiter.getByText('Recruitment status updated.')).toBeVisible()
  await recruiter.getByLabel('Recruitment status').selectOption('shortlisted')
  await recruiter.getByLabel('Decision reason').fill('Synthetic review complete.')
  await recruiter.getByRole('button', { name: 'Save status' }).click()
  await expect(recruiter.getByRole('dialog').getByRole('button', { name: 'Cancel' })).toBeFocused()
  await recruiter.getByRole('button', { name: 'Confirm decision' }).click()
  await expect(recruiter.getByRole('definition').filter({ hasText: /^Shortlisted$/ })).toBeVisible()
  await capture(recruiter, 'candidate-details')
  await recruiter.getByRole('link', { name: 'All candidates' }).click()
  await expect(recruiter.getByRole('link', { name: 'Taylor Example' })).toBeVisible()
  await capture(recruiter, 'candidates')

  const stranger = await request.post(api + '/auth/register', { data: { email: 'other-workflow@example.test', password: randomUUID() } })
  const otherHeaders = { Authorization: 'Bearer ' + (await stranger.json()).access_token }
  expect((await request.get(api + `/recruiter/candidates/${candidateId}`, { headers: otherHeaders })).status()).toBe(404)
  expect((await request.get(api + `/recruiter/interviews/reports/${reference}`, { headers: otherHeaders })).status()).toBe(404)
  expect((await request.get(api + `/recruiter/analytics?job_id=${jobId}`, { headers: otherHeaders })).status()).toBe(404)
  const publicResponse = await request.get(api + '/session/' + row.session_id + '/resume')
  expect(await publicResponse.text()).not.toMatch(/Synthetic review note|Portfolio reviewed|shortlisted|Synthetic review complete/)

  await recruiter.goto('/app/')
  const persisted = await (await request.get(api + '/recruiter/analytics', { headers })).json()
  expect(persisted.metrics).toMatchObject({ total_jobs: 1, active_jobs: 1, candidates: 1, applications: 1,
    invitations: 1, initialized: 1, completed: 1, completion_rate: 1 })
  expect(persisted.stages.shortlisted).toBe(1)
  const metrics = recruiter.getByRole('region', { name: 'Recruitment analytics' })
  for (const label of ['Active jobs', 'Unique profiles', 'Applications', 'Invitations issued', 'Interviews initialized', 'Interviews completed']) {
    await expect(metrics.getByText(label, { exact: true }).locator('..').getByText('1', { exact: true })).toBeVisible()
  }
  await expect(metrics.getByText('100.0%', { exact: true })).toBeVisible()
  await capture(recruiter, 'dashboard')
  const otherCandidate = await request.post(api + '/recruiter/candidates', { headers,
    data: { full_name: 'Jordan Example', email: 'workflow-second@example.test' } })
  expect(otherCandidate.status()).toBe(201)
  const { id: secondId } = await otherCandidate.json()
  expect((await request.post(api + `/recruiter/candidates/${secondId}/applications`, { headers, data: { job_id: jobId } })).status()).toBe(200)
  await recruiter.goto(jobUrl)
  await recruiter.getByRole('link', { name: 'Compare candidates' }).click()
  await recruiter.getByRole('checkbox', { name: 'Taylor Example' }).check()
  await recruiter.getByRole('checkbox', { name: 'Jordan Example' }).check()
  const picker = recruiter.getByLabel('Interview attempt for Taylor Example')
  await expect(picker.locator('option')).toHaveCount(2)
  await picker.selectOption({ index: 1 })
  await recruiter.getByRole('button', { name: 'Compare selected (2)' }).click()
  await expect(recruiter.getByText('Overall 8/10')).toBeVisible()
  await capture(recruiter, 'comparison')
  await recruiterContext.close()
})
