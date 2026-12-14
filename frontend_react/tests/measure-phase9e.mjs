// Run against a locally served production build. All API responses are synthetic.
import { chromium } from '@playwright/test'
import { createHash } from 'node:crypto'

const base = process.argv[2]
if (!base || new URL(base).hostname !== '127.0.0.1') throw Error('Pass a loopback production preview URL.')
const job = 'f21bbcd4-da7e-4df6-b676-a2fc88a0f405'
const name = 'Synthetic Candidate'
const date = '2026-01-10T12:00:00Z'
const candidates = Array.from({ length: 36 }, (_, i) => {
  const id = `fixture-${i}`
  return { session_id: id, reference: createHash('sha256').update(id).digest('hex'),
    name: i === 0 ? name : `Synthetic Candidate ${i}`, status: 'COMPLETED', created_at: date,
    role_name: 'Synthetic Engineer', email: null, final_score: '8.0/10', trust_score: 100, proctor_flags: [],
    transcript: Array.from({ length: 5 }, () => ({ question: 'Describe how you test retries.',
      answer: 'Use controlled dependency failures and verify idempotent recovery. '.repeat(8) })) }
})
const compact = candidates.map(({ reference, name, status, created_at, role_name, email, final_score }) =>
  ({ reference, name, status, created_at, role_name, email, final_score }))
const jobList = { total: 1, items: [{ id: job, title: 'Synthetic Engineer', version: 1, status: 'active',
  description: 'Evaluate synthetic technical answers.', department: '', employment_type: 'full_time', experience_requirements: '',
  location: '', work_arrangement: 'remote', required_skills: [], competencies: ['Testing'], difficulty: 'intermediate',
  duration_minutes: 25, created_at: date, updated_at: date }] }
const analytics = { start: '2026-01-01', end: '2026-01-31', more_jobs: false, stages: {}, jobs: [], trend: [], activity: [], metrics: {
  total_jobs: 1, active_jobs: 1, candidates: 36, applications: 36, invitations: 36, initialized: 36,
  completed: 36, completed_with_start: 36, terminal_missing_start: 0, completion_rate: 1,
} }
const browser = await chromium.launch({ executablePath: process.env.HIREPILOT_CHROMIUM_PATH })
const samples = []
try {
  for (let i = 0; i < 8; i++) {
    const context = await browser.newContext({ viewport: { width: 1440, height: 900 } })
    const page = await context.newPage()
    const expires = Math.floor(Date.now() / 1000) + 600
    const fixture = 'synthetic.' + Buffer.from(JSON.stringify({ exp: expires })).toString('base64url') + '.fixture'
    let historyBytes = 0
    await page.route('**/api/**', route => {
      const path = new URL(route.request().url()).pathname
      let payload
      if (path.endsWith('/sessions') || path.endsWith('/summaries')) {
        payload = path.endsWith('/summaries') ? compact : candidates
        historyBytes = Buffer.byteLength(JSON.stringify(payload))
      } else if (path.endsWith('/analytics')) payload = analytics
      else if (path.endsWith('/assessments')) payload = { coverage: {}, methods: [], groups: [], more_groups: false }
      else if (path.endsWith('/jobs')) payload = jobList
      else return route.fulfill({ status: 404, json: {} })
      return route.fulfill({ json: payload })
    })
    await page.addInitScript(value => {
      sessionStorage.setItem('hirepilot.recruiter.session', value)
      document.addEventListener('click', event => {
        if (event.target.closest?.('nav a')?.textContent.trim() === 'Jobs') performance.mark('jobs-click')
      }, true)
      const observer = new MutationObserver(() => {
        if (!performance.getEntriesByName('dashboard-ready').length &&
            [...document.querySelectorAll('table tbody strong')].some(item => item.textContent.trim() === 'Synthetic Candidate') &&
            [...document.querySelectorAll('dl dt')].some(item => item.textContent.trim() === 'Unique profiles')) {
          performance.mark('dashboard-ready')
        }
        if (performance.getEntriesByName('jobs-click').length && !performance.getEntriesByName('jobs-ready').length &&
            document.querySelector('h1')?.textContent.trim() === 'Jobs' && document.querySelector('.job-link')) {
          performance.mark('jobs-ready')
        }
      })
      observer.observe(document, { childList: true, subtree: true })
    }, fixture)
    const dashboardSelector = page.getByRole('region', { name: 'Recruitment analytics' })
    await page.goto(`${base}/app/`, { waitUntil: 'domcontentloaded' })
    await page.getByText(name, { exact: true }).waitFor()
    await dashboardSelector.getByText('Unique profiles', { exact: true }).waitFor()
    const summary = await page.evaluate(() => ({
      dom: performance.getEntriesByType('navigation')[0].domContentLoadedEventEnd,
      dashboardMs: performance.getEntriesByName('dashboard-ready')[0].startTime,
      jsEncodedBytes: performance.getEntriesByType('resource').filter(item => /\.js$/.test(item.name))
        .reduce((sum, item) => sum + item.encodedBodySize, 0),
    }))
    await page.getByRole('navigation').getByRole('link', { name: 'Jobs', exact: true }).click()
    await page.getByRole('link', { name: 'Synthetic Engineer', exact: true }).waitFor()
    const navigationMs = await page.evaluate(() => performance.getEntriesByName('jobs-ready')[0].startTime -
      performance.getEntriesByName('jobs-click')[0].startTime)
    if (i) samples.push({ ...summary, navigationMs, historyBytes })
    await context.close()
  }
} finally {
  await browser.close()
}
const median = values => [...values].sort((a, b) => a - b)[Math.floor(values.length / 2)]
console.log(JSON.stringify({ runs: samples.length, medians: Object.fromEntries(Object.keys(samples[0]).map(key =>
  [key, Math.round(median(samples.map(sample => sample[key])) * 100) / 100])) }, null, 2))
