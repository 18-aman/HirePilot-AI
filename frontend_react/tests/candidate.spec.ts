import { expect, test } from '@playwright/test'
import type { Page } from '@playwright/test'

const url = '/app/candidate?token=synthetic-invitation'
const session = '/api/session/synthetic-invitation'
const active = {
  status: 'success', turn_id: 'first-turn', question: 'How do you make a retry safe?',
  audio_url: '/session/synthetic-invitation/audio/first-turn',
  server_time: '2025-01-01T00:00:00.000Z', expires_at: '2025-01-01T00:02:00.000Z',
  remaining_seconds: 120, proctor_consent: false, pending_submission: false, completed_turns: [],
}
const terminal = { status: 'terminated', reason: 'completed', message: 'Interview complete.' }

async function resume(page: Page, state: object = active) {
  await page.route('**' + session, (route) => route.fulfill({ json: { status: 'in_progress' } }))
  await page.route('**' + session + '/resume', (route) => route.fulfill({ json: state }))
}

test('text-only questions omit playback while keeping typed and microphone answers available', async ({ page }) => {
  await resume(page, { ...active, audio_url: '' })
  await page.goto(url)
  await expect(page.getByRole('heading', { name: active.question })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Load question audio' })).toHaveCount(0)
  await expect(page.getByRole('button', { name: 'Record answer' })).toBeEnabled()
  await expect(page.getByLabel('Your answer')).toBeEnabled()
})

test('candidate entry is public and handles missing, invalid, expired and completed links', async ({ page }) => {
  await page.goto('/app/candidate')
  await expect(page.getByRole('heading', { name: 'Invitation link required' })).toBeVisible()
  for (const status of [404, 410]) {
    await page.route('**' + session, (route) => route.fulfill({ status, json: { detail: 'Unavailable' } }))
    await page.goto(url)
    await expect(page.getByRole('heading', { name: 'Invitation unavailable' })).toBeVisible()
    await page.unroute('**' + session)
  }
  await page.route('**' + session, (route) => route.fulfill({ json: terminal }))
  await page.goto(url)
  await expect(page.getByRole('heading', { name: 'Interview ended' })).toBeVisible()
})

test('an invalid PDF is recoverable and setup starts from the server clock without media permissions', async ({ page }) => {
  let uploads = 0
  let permissions = 0
  page.on('request', (request) => { if (request.url().endsWith('/interview/proctor/frame')) permissions++ })
  await page.addInitScript(() => {
    Object.defineProperty(navigator.mediaDevices, 'getUserMedia', {
      value: () => { throw new Error('Unexpected permission request') },
    })
  })
  await page.clock.install({ time: new Date('2040-01-01T00:00:00Z') })
  await page.route('**' + session, (route) => {
    expect(route.request().headers().authorization).toBeUndefined()
    return route.fulfill({ json: { status: 'ready', role_name: 'Fixture engineer', email: 'candidate@example.test' } })
  })
  await page.route('**' + session + '/resume', (route) => route.fulfill({ json: { status: 'ready' } }))
  await page.route('**/api/interview/parse-resume', (route) => {
    expect(route.request().postData()).toContain('synthetic-invitation')
    return ++uploads === 1
      ? route.fulfill({ status: 422, json: { detail: 'Export a readable PDF and try again.' } })
      : route.fulfill({ json: { text: 'Synthetic resume' } })
  })
  await page.route('**/api/interview/start', (route) => {
    expect(route.request().postDataJSON()).toMatchObject({ resume_text: 'Synthetic resume', proctor_consent: false })
    return route.fulfill({ json: active })
  })
  await page.goto(url)
  await expect(page.getByRole('heading', { name: 'Interview for Fixture engineer' })).toBeVisible()
  await page.getByLabel('Full name').fill('Synthetic Candidate')
  await expect(page.getByLabel('Email on your invitation')).toHaveValue('candidate@example.test')
  await page.getByLabel('Resume PDF').setInputFiles({ name: 'resume.pdf', mimeType: 'application/pdf', buffer: Buffer.from('fixture') })
  await page.getByRole('button', { name: 'Start interview' }).click()
  await expect(page.getByRole('alert')).toContainText('Export a readable PDF')
  await page.getByRole('button', { name: 'Start interview' }).click()
  await expect(page.getByRole('heading', { name: active.question })).toBeVisible()
  await expect(page.getByRole('timer')).toHaveText('2:00')
  await expect(page.getByRole('button', { name: 'Enable camera' })).toHaveCount(0)
  expect(permissions).toBe(0)
})

test('lost response retries the same answer once and reconciles the current turn', async ({ page }) => {
  await resume(page)
  const payloads: unknown[] = []
  await page.route('**/api/interview/answer', async (route) => {
    payloads.push(route.request().postDataJSON())
    if (payloads.length === 1) await route.abort()
    else await route.fulfill({ json: terminal })
  })
  await page.goto(url)
  await page.getByLabel('Your answer').fill('Use the turn ID.')
  await page.getByRole('button', { name: 'Submit text answer' }).click()
  await expect(page.getByRole('button', { name: 'Submit text answer' })).toBeDisabled()
  await expect(page.getByRole('button', { name: 'Retry original answer' })).toBeVisible()
  expect(payloads).toHaveLength(1)
  await page.getByRole('button', { name: 'Retry original answer' }).click()
  await expect(page.getByRole('heading', { name: 'Interview ended' })).toBeVisible()
  expect(payloads).toEqual([payloads[0], payloads[0]])
})

test('refresh recovers a staged answer without resending the candidate payload', async ({ page }) => {
  await resume(page, { ...active, pending_submission: true })
  await page.route('**/api/interview/answer', () => { throw new Error('Answer should not be resent') })
  await page.route('**/api/interview/resume-pending', (route) => {
    expect(route.request().postDataJSON()).toMatchObject({ turn_id: 'first-turn' })
    return route.fulfill({ json: terminal })
  })
  await page.goto(url)
  await page.reload()
  await expect(page.getByLabel('Your answer')).toBeDisabled()
  await page.getByRole('button', { name: 'Recover saved answer' }).click()
  await expect(page.getByRole('heading', { name: 'Interview ended' })).toBeVisible()
})

test('a response lost after commit resumes the next turn without resending', async ({ page }) => {
  await resume(page)
  let attempts = 0
  await page.route('**' + session + '/resume', (route) => route.fulfill({ json: attempts ? {
    ...active, turn_id: 'second-turn', question: 'How do you check whether an answer was saved?',
    audio_url: '/session/synthetic-invitation/audio/second-turn', remaining_seconds: 40,
    server_time: '2025-01-01T00:01:20.000Z',
    completed_turns: [{ turn_id: active.turn_id, question: active.question, answer: 'Use the turn ID.' }],
  } : active }))
  await page.route('**/api/interview/answer', async (route) => { attempts++; await route.abort() })
  await page.goto(url)
  await page.getByLabel('Your answer').fill('Use the turn ID.')
  await page.getByRole('button', { name: 'Submit text answer' }).click()
  await expect(page.getByRole('heading', { name: 'How do you check whether an answer was saved?' })).toBeVisible()
  await expect(page.getByLabel('Your answer')).toBeEnabled()
  await expect(page.getByLabel('Your answer')).toHaveValue('')
  await expect(page.getByRole('button', { name: 'Retry original answer' })).toHaveCount(0)
  await page.getByText('Saved answers').click()
  await expect(page.getByText('Use the turn ID.', { exact: true })).toBeVisible()
  expect(attempts).toBe(1)
})

test('under clock skew, an early timeout rebases and waits for server confirmation', async ({ page }) => {
  await page.clock.install({ time: new Date('2040-01-01T00:00:00Z') })
  await resume(page, { ...active, expires_at: '2025-01-01T00:00:02.000Z', remaining_seconds: 2 })
  let calls = 0
  await page.route('**/api/interview/event', (route) => {
    expect(route.request().postDataJSON()).toMatchObject({ event: 'timeout' })
    return ++calls === 1 ? route.fulfill({ status: 409, json: {
      detail: { code: 'deadline_not_reached', server_time: '2025-01-01T00:00:01.000Z',
        expires_at: '2025-01-01T00:00:02.000Z', remaining_seconds: 1 },
    } }) : route.fulfill({ json: { ...terminal, reason: 'timeout' } })
  })
  await page.goto(url)
  await expect(page.getByRole('timer')).toHaveText('0:02')
  await page.clock.fastForward(2000)
  await expect(page.getByRole('timer')).toHaveText('0:01')
  await page.clock.fastForward(1000)
  await expect(page.getByRole('heading', { name: 'Interview ended' })).toBeVisible()
  expect(calls).toBe(2)
})

test('device denial and audio failure keep text and keyboard controls available at 320px', async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 750 })
  await page.addInitScript(() => {
    Object.defineProperty(navigator.mediaDevices, 'getUserMedia', {
      value: () => Promise.reject(new DOMException('Denied', 'NotAllowedError')),
    })
  })
  await resume(page, { ...active, proctor_consent: true })
  await page.route('**' + session + '/audio/first-turn', (route) => route.fulfill({ status: 503 }))
  await page.route('**/api/interview/monitoring/stop', (route) => route.fulfill({ json: { status: 'success' } }))
  await page.goto(url)
  await expect(page.getByRole('heading', { name: active.question })).toBeVisible()
  await page.keyboard.press('Tab')
  await expect(page.getByRole('button', { name: 'Load question audio' })).toBeFocused()
  await page.keyboard.press('Enter')
  await expect(page.getByText('Audio is unavailable.', { exact: false })).toBeVisible()
  await page.getByRole('button', { name: 'Record answer' }).click()
  await expect(page.getByText('Microphone access is unavailable.', { exact: false })).toBeVisible()
  await page.getByRole('button', { name: 'Enable camera' }).click()
  await expect(page.getByText('Camera access is unavailable.', { exact: false })).toBeVisible()
  await page.getByRole('button', { name: 'Withdraw camera consent' }).click()
  await expect(page.getByRole('button', { name: 'Enable camera' })).toHaveCount(0)
  await expect(page.getByLabel('Your answer')).toBeEnabled()
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(320)
})

test('voice capture is explicit and the recording is submitted with its turn ID', async ({ page }) => {
  await page.addInitScript(() => {
    Object.defineProperty(navigator.mediaDevices, 'getUserMedia', {
      value: () => Promise.resolve({ getTracks: () => [{ stop: () => undefined }] }),
    })
    class SyntheticRecorder {
      static isTypeSupported() { return true }
      mimeType = 'audio/webm'
      state = 'inactive'
      ondataavailable?: (event: { data: Blob }) => void
      onstop?: () => void
      start() { this.state = 'recording' }
      stop() {
        this.state = 'inactive'
        this.ondataavailable?.({ data: new Blob(['synthetic recording'], { type: this.mimeType }) })
        this.onstop?.()
      }
    }
    Object.defineProperty(window, 'MediaRecorder', { value: SyntheticRecorder })
  })
  await resume(page)
  let attempts = 0
  await page.route('**/api/interview/answer/audio', (route) => {
    attempts++
    const body = route.request().postData()
    expect(body).toContain('first-turn')
    expect(body).toContain('answer.webm')
    expect(body).toContain('synthetic recording')
    return route.fulfill({ json: terminal })
  })
  await page.goto(url)
  await page.getByRole('button', { name: 'Record answer' }).click()
  await page.getByRole('button', { name: 'Stop recording' }).click()
  await expect(page.getByText('Recording ready.', { exact: false })).toBeVisible()
  expect(attempts).toBe(0)
  await page.getByRole('button', { name: 'Submit recording' }).click()
  await expect(page.getByRole('heading', { name: 'Interview ended' })).toBeVisible()
  expect(attempts).toBe(1)
})
