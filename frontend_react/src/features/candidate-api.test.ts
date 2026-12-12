import { afterEach, expect, test, vi } from 'vitest'
import { candidateApi, deadlineFromServer } from './candidate-api'
import type { Question } from './candidate-api'

afterEach(() => vi.unstubAllGlobals())

test('deadline is anchored to server duration and monotonic time', () => {
  expect(deadlineFromServer({
    server_time: '2025-01-01T00:00:03.500Z', expires_at: '2025-01-01T00:00:05Z', remaining_seconds: 2,
  }, 81_000)).toBe(82_500)
})

test('candidate transport omits credentials and surfaces malformed lifecycle data', async () => {
  const fetch = vi.fn(async () => Response.json({ status: 'success', question: 'Missing turn and clock' }))
  vi.stubGlobal('fetch', fetch)
  await expect(candidateApi('test session').resume()).rejects.toMatchObject({ status: 0 })
  expect(fetch).toHaveBeenCalledWith('/api/session/test%20session/resume', expect.objectContaining({
    credentials: 'omit', cache: 'no-store', redirect: 'error', referrerPolicy: 'no-referrer',
  }))
})

test('question audio will not fetch a URL outside the current session and turn', async () => {
  const fetch = vi.fn()
  vi.stubGlobal('fetch', fetch)
  const api = candidateApi('fixture')
  for (const audio_url of ['https://example.test/audio', '/session/another/audio/turn', '//example.test/audio']) {
    await expect(api.audio({ audio_url, turn_id: 'turn' } as Question, new AbortController().signal)).rejects.toThrow('unavailable')
  }
  expect(fetch).not.toHaveBeenCalled()
})
