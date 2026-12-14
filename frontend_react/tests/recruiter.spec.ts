import { expect, test } from '@playwright/test'
import type { Page } from '@playwright/test'
import { createHash } from 'node:crypto'

const storedKey = 'hirepilot.recruiter.session'
const token = () => 'mock.' + Buffer.from(JSON.stringify({ exp: Math.floor(Date.now() / 1000) + 300 })).toString('base64url') + '.signature'
const sessions = [
  { session_id: 'synthetic-current-secret', name: 'Kai Example', email: 'kai@example.test', role_name: 'Backend Engineer',
    created_at: '2026-01-02T14:00:00Z', status: 'INCOMPLETE', final_score: 'N/A', trust_score: 62, proctor_flags: ['TAB_SWITCH'],
    transcript: [
      { turn_id: 'turn-one', question: 'How does an index help a query?', answer: 'It avoids a full scan.', competency: 'Database indexing',
        evaluation: { technical_correctness_rating: 0, evaluation_method: 'rubric-v2', evaluator_version: 'anchor-v2',
          criterion_assessments: [{ concept: 'Access path', score: 0, weight: 100, explanation: 'The explanation lacks a trade-off.',
            evidence: [{ quote: 'It avoids a full scan.', source: 'current_answer' }] }] },
        grounding: { status: 'cited_reviewed_evidence', citations: [{ chunk_id: 'db/example', quote: 'A supported premise.',
          source: { revision: 'v1', source_url: 'https://example.test/docs' } }] } },
      { turn_id: 'turn-two', status: 'unscored', question: 'What happens during a rebuild?', answer: 'An existing answer.' },
    ] },
  { session_id: 'synthetic-legacy-secret', email: 'legacy@example.test', role_name: 'Python Engineer',
    created_at: '2026-01-01T14:00:00Z', status: 'COMPLETED', final_score: '7.0/10', trust_score: 100, proctor_flags: [],
    transcript: [{ question: 'What is a generator?', answer: 'A lazy iterator.' }] },
]
async function mockSessions(page: Page) {
  const summaries = sessions.map(({ session_id, transcript: _, trust_score: __, proctor_flags: ___, ...item }) =>
    ({ ...item, reference: createHash('sha256').update(session_id).digest('hex') }))
  await page.route('**/api/recruiter/interviews/summaries', async (route) => {
    expect(route.request().headers().authorization?.startsWith('Bearer ')).toBeTruthy()
    await route.fulfill({ json: summaries })
  })
  await page.route('**/api/recruiter/interviews/reports/*', async route => {
    const index = summaries.findIndex(item => route.request().url().endsWith(item.reference))
    if (index < 0) await route.fulfill({ status: 404, json: { detail: 'Report unavailable.' } })
    else await route.fulfill({ json: { ...summaries[index], transcript: sessions[index].transcript,
      trust_score: sessions[index].trust_score, proctor_flags: sessions[index].proctor_flags } })
  })
}
async function signInStorage(page: Page) {
  await page.addInitScript(({ key, value }) => {
    if (!sessionStorage.getItem('mock-session-seeded')) {
      sessionStorage.setItem(key, value)
      sessionStorage.setItem('mock-session-seeded', 'yes')
    }
  }, { key: storedKey, value: token() })
}

test('protected route redirects, authenticates with JSON, restores a session and signs out', async ({ page }) => {
  await mockSessions(page)
  await page.route('**/api/auth/login', async (route) => {
    expect(route.request().postDataJSON()).toEqual({ email: 'recruiter@example.test', password: 'mock password' })
    await route.fulfill({ json: { access_token: token(), token_type: 'bearer' } })
  })
  await page.goto('/app/interviews')
  await expect(page.getByRole('heading', { name: 'Sign in to HirePilot' })).toBeVisible()
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page.getByText('Enter a valid email address.')).toBeVisible()
  await page.getByLabel('Work email').fill('recruiter@example.test')
  await page.getByLabel('Password', { exact: true }).fill('mock password')
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page.getByRole('heading', { name: 'Interview overview' })).toBeVisible()
  await expect(page.getByRole('region', { name: 'Interview session counts' })).toContainText('Total sessions2')
  await page.reload()
  await expect(page.getByText('Kai Example')).toBeVisible()
  await page.getByRole('button', { name: 'Sign out' }).click()
  await expect(page.getByRole('heading', { name: 'Sign in to HirePilot' })).toBeVisible()
})

test('registration and provider authorization expiry', async ({ page }) => {
  await page.route('**/api/auth/register', async (route) => {
    expect(route.request().postDataJSON().email).toBe('new@example.test')
    await route.fulfill({ json: { access_token: token(), token_type: 'bearer' } })
  })
  await page.route('**/api/recruiter/interviews/summaries', (route) => route.fulfill({ status: 401, json: { detail: 'Expired' } }))
  await page.goto('/app/login')
  await page.getByRole('link', { name: 'Create an account' }).click()
  await page.getByLabel('Work email').fill('new@example.test')
  await page.getByLabel('Password', { exact: true }).fill('synthetic registration password')
  await page.getByRole('button', { name: 'Create account' }).click()
  await expect(page.getByText('Your session expired. Sign in to continue.')).toBeVisible()
  expect(await page.evaluate((key) => sessionStorage.getItem(key), storedKey)).toBeNull()
})

test('batch invite prevents concurrent posts, preserves link format and flags missing results', async ({ page }) => {
  await signInStorage(page)
  let posts = 0
  await page.route('**/api/recruiter/sessions', async (route) => {
    if (route.request().method() !== 'POST') return route.fulfill({ json: sessions })
    posts += 1
    expect(route.request().headers()["idempotency-key"]).toMatch(/^[a-f0-9-]{36}$/)
    expect(route.request().postDataJSON()).toEqual({ role_name: 'Engineer', job_description: 'Synthetic job description',
      candidate_emails: ['kai@example.test', 'other@example.test'] })
    await new Promise((resolve) => setTimeout(resolve, 200))
    await route.fulfill({ json: [sessions[0]] })
  })
  await page.goto('/app/interviews/new')
  await page.getByLabel('Role title').fill('Engineer')
  await page.getByLabel('Job description').fill('Synthetic job description')
  await page.getByLabel('Candidate emails').fill('kai@example.test, other@example.test')
  await page.getByRole('button', { name: 'Create invitations' }).dblclick()
  await expect(page.getByRole('alert')).toContainText('Some invitations were unconfirmed')
  await expect(page.getByLabel('kai@example.test').last()).toHaveValue(/\/candidate\.html\?token=synthetic-current-secret$/)
  expect(posts).toBe(1)
  const download = page.waitForEvent('download')
  await page.getByRole('button', { name: 'Export CSV' }).click()
  expect((await download).suggestedFilename()).toBe('interview_links.csv')
})

test('ambiguous invite transport failure retries the original batch key and payload', async ({ page }) => {
  await signInStorage(page)
  const attempts: { key: string | undefined; body: unknown }[] = []
  await page.route('**/api/recruiter/sessions', (route) => {
    const request = route.request()
    if (request.method() !== 'POST') return route.fulfill({ json: [] })
    attempts.push({ key: request.headers()['idempotency-key'], body: request.postDataJSON() })
    return route.fulfill({ status: 503, json: { detail: 'Unknown' } })
  })
  await page.goto('/app/interviews/new')
  await page.getByLabel('Role title').fill('Engineer')
  await page.getByLabel('Job description').fill('Synthetic job description')
  await page.getByLabel('Candidate emails').fill('kai@example.test')
  await page.getByRole('button', { name: 'Create invitations' }).click()
  await expect(page.getByRole('alert')).toContainText('Review interview history')
  await expect(page.getByRole('button', { name: 'Create invitations' })).toBeDisabled()
  await page.getByRole('button', { name: 'Retry same batch' }).click()
  await expect.poll(() => attempts.length).toBe(2)
  expect(attempts[0].key).toBeTruthy()
  expect(attempts[1]).toEqual(attempts[0])
})

test('history finds historical and current reports with scores, evidence and version', async ({ page }) => {
  await signInStorage(page)
  await mockSessions(page)
  await page.goto('/app/interviews')
  await page.getByLabel('Filter by status').selectOption('COMPLETED')
  await expect(page.getByText('Kai Example')).toHaveCount(0)
  await page.getByRole('link', { name: 'View report for legacy@example.test' }).click()
  await expect(page.getByText('A lazy iterator.')).toBeVisible()
  await expect(page.getByText('7.0/10')).toBeVisible()
  await page.getByRole('link', { name: 'Interview history', exact: true }).click()
  await page.getByLabel('Search by candidate or role').fill('kai')
  await page.getByRole('link', { name: 'View report for Kai Example' }).click()
  expect(page.url()).not.toContain('synthetic-current-secret')
  await expect(page.getByText('This interview is incomplete.', { exact: false })).toBeVisible()
  await expect(page.getByText('Unscored', { exact: true })).toBeVisible()
  await expect(page.getByText('0/10', { exact: true })).toHaveCount(2)
  await expect(page.getByText('Evaluator version: anchor-v2')).toBeVisible()
  await page.getByText('Criterion assessments and answer evidence').click()
  await expect(page.getByText('The explanation lacks a trade-off.')).toBeVisible()
  await page.getByText('Question sources and provenance').click()
  await expect(page.getByText('A supported premise.')).toBeVisible()
  await expect(page.getByText('TAB SWITCH')).toBeVisible()
})

test('shows loading, denied access and successful retry of history', async ({ page }) => {
  await signInStorage(page)
  let allow = false
  await page.route('**/api/recruiter/interviews/summaries', async (route) => {
    await new Promise((resolve) => setTimeout(resolve, 200))
    await route.fulfill(allow ? { json: [] } : { status: 403, json: { detail: 'Forbidden' } })
  })
  await page.goto('/app/interviews')
  await expect(page.getByText('Loading interview history...')).toBeVisible()
  await expect(page.getByRole('alert')).toContainText('You do not have access')
  allow = true
  await page.getByRole('button', { name: 'Try again' }).click()
  await expect(page.getByText('No interviews yet')).toBeVisible()
})

for (const width of [1440, 820, 375, 320]) {
  test(`overview fits ${width}px and supports keyboard navigation`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 })
    await signInStorage(page)
    await mockSessions(page)
    await page.goto('/app/')
    await expect(page.getByText('Kai Example')).toBeVisible()
    await expect(page.getByRole('navigation', { name: 'Workspace' })).toBeVisible()
    const overflow = await page.evaluate(() => ({
      width: document.documentElement.scrollWidth,
      outside: [...document.querySelectorAll('body *')].filter((e) => e.getBoundingClientRect().right > innerWidth)
        .slice(0, 12).map((e) => [e.tagName, e.className, Math.round(e.getBoundingClientRect().right)]),
    }))
    expect(overflow.width, JSON.stringify(overflow.outside)).toBe(width)
    await page.getByRole('link', { name: 'Skip to main content' }).focus()
    await page.keyboard.press('Enter')
    await expect(page.getByRole('main')).toBeFocused()
    await page.getByRole('navigation').getByRole('link', { name: 'Interviews', exact: true }).focus()
    await page.keyboard.press('Enter')
    await expect(page.getByRole('heading', { name: 'Interview history' })).toBeVisible()
    await expect(page.getByLabel('Search by candidate or role')).toBeVisible()
  })
}

test('development proxy preserves legacy candidate URLs and forwards recruiter API paths', async ({ request }) => {
  const legacy = await request.get('/candidate.html?token=synthetic-link')
  expect(legacy.ok()).toBe(true)
  expect(await legacy.text()).toContain('Candidate Portal')
  expect((await request.get('/candidate.js?v=2')).ok()).toBe(true)
  expect((await request.get('/recruiter.html')).ok()).toBe(true)
  const api = await request.get('/api/recruiter/sessions', { headers: { Authorization: 'Bearer synthetic-proxy-test' } })
  expect(api.ok()).toBe(true)
  expect(await api.json()).toEqual([])
  expect((await request.get('/recruiter/sessions', { headers: { Authorization: 'Bearer synthetic-proxy-test' } })).ok()).toBe(true)
  expect((await request.get('/api/not-a-route')).status()).toBe(404)
})

test('legacy candidate starts with narrowed metadata and resumes without enabling camera', async ({ page }) => {
  let started = false
  await page.addInitScript(() => {
    Object.defineProperty(navigator.mediaDevices, 'getUserMedia', {
      value: () => { throw new Error('Unexpected device access without consent') },
    })
  })
  await page.route(/^http:\/\/127\.0\.0\.1:4174\/(session|interview)\//, async (route) => {
    const request = route.request()
    const path = new URL(request.url()).pathname
    const active = { status: 'success', turn_id: 'synthetic-turn', question: 'Synthetic interview question?',
      expires_at: '2099-01-01T00:00:00Z', server_time: '2099-01-01T00:00:00Z',
      remaining_seconds: started ? 20 : 30, proctor_consent: false }
    if (path === '/session/synthetic-link/resume') return route.fulfill({ json: started ? active : { status: 'ready' } })
    if (path === '/session/synthetic-link') return route.fulfill({ json: {
      status: 'ready', email: 'candidate@example.invalid', role_name: 'Synthetic role',
    } })
    if (path === '/interview/parse-resume') {
      expect(request.postData()).toContain('synthetic-link')
      return route.fulfill({ json: { text: 'Synthetic resume text' } })
    }
    if (path === '/interview/start') {
      expect(request.postDataJSON().proctor_consent).toBe(false)
      started = true
      return route.fulfill({ json: { ...active, remaining_seconds: 30 } })
    }
    throw new Error('Unexpected mocked candidate API path')
  })
  await page.goto('/candidate.html?token=synthetic-link')
  await expect(page.locator('#email')).toHaveValue('candidate@example.invalid')
  await page.locator('#name').fill('Synthetic candidate')
  await page.locator('#resume-file').setInputFiles({ name: 'resume.pdf', mimeType: 'application/pdf',
    buffer: Buffer.from('%PDF-1.7 synthetic') })
  await page.getByRole('button', { name: 'Start Interview' }).click()
  await expect(page.locator('#current-question-text')).toHaveText('Synthetic interview question?')
  await expect(page.locator('#interview-timer')).toHaveText(/00:(30|29)/)
  await expect(page.locator('#proctor-status')).toHaveText('Camera off')
  await page.reload()
  await page.getByRole('button', { name: 'Resume Interview' }).click()
  await expect(page.locator('#interview-timer')).toHaveText(/00:(20|19)/)
})

test('legacy recruiter renders role markup as text through its local API', async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem('hirepilot_token', 'synthetic-recruiter'))
  await page.route('**/recruiter/sessions', (route) => route.fulfill({ json: [{
    session_id: 'fixture', role_name: '<em>Literal fixture</em>', email: 'candidate@example.test',
    status: 'COMPLETED', final_score: '8.0/10', transcript: [],
  }] }))
  await page.goto('/recruiter.html')
  await expect(page.getByText('<em>Literal fixture</em>', { exact: true })).toBeVisible()
  await expect(page.locator('#sessions-body em')).toHaveCount(0)
})
