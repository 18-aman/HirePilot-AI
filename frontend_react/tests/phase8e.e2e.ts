import { expect, test } from '@playwright/test'
import { spawn } from 'node:child_process'
import type { ChildProcessWithoutNullStreams } from 'node:child_process'
import { randomUUID } from 'node:crypto'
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

async function start(cacheUnavailable = false) {
  // Never re-use an unknown process on the fixed fixture port.
  expect(await fetch(api + '/keep-alive').then(() => true, () => false)).toBe(false)
  const args = ['tests/phase8e_server.py', schema]
  if (cacheUnavailable) args.push('--cache-unavailable')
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

test('real browser, offline providers, FastAPI, PostgreSQL and Redis sustain recruiter-to-report flow', async ({ browser, request }) => {
  await start()
  await mkdir(screenshots, { recursive: true })
  const recruiter = await browser.newPage({ viewport: { width: 1440, height: 960 }, reducedMotion: 'reduce' })
  const candidate = await browser.newPage({ viewport: { width: 768, height: 900 }, reducedMotion: 'reduce' })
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
