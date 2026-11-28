import { beforeEach, expect, it, vi } from 'vitest'

const apiFetch = vi.fn()
vi.mock('@/lib/api', () => ({
  apiFetch: (...args: unknown[]) => apiFetch(...args),
  apiUrl: (path: string) => path,
}))

import { SatApiError, satApi } from '@/features/sat/api'

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })

beforeEach(() => apiFetch.mockReset())

it('gets the profile', async () => {
  apiFetch.mockResolvedValue(json({ onboarded: false }))
  expect(await satApi.profile()).toEqual({ onboarded: false })
  expect(apiFetch.mock.calls[0][0]).toBe('/api/sat/profile')
})

it('posts an answer as JSON', async () => {
  apiFetch.mockResolvedValue(json({ correct: true, correct_answer: 'B' }))
  await satApi.answer({ question_id: 'q1', answer: 'B', time_seconds: 4 })
  const [url, init] = apiFetch.mock.calls[0]
  expect(url).toBe('/api/sat/practice/answer')
  expect(init.method).toBe('POST')
  expect(JSON.parse(init.body)).toEqual({ question_id: 'q1', answer: 'B', time_seconds: 4 })
})

it('turns structured server errors into SatApiError with code and hint', async () => {
  apiFetch.mockResolvedValue(json({ detail: { code: 'not_logged_in', hint: 'Run /login' } }, 503))
  const err = await satApi.explain({ question_id: 'q', answer: 'A' }).catch(e => e)
  expect(err).toBeInstanceOf(SatApiError)
  expect(err).toMatchObject({ code: 'not_logged_in', hint: 'Run /login', status: 503 })
})

it('survives a non-JSON error body', async () => {
  apiFetch.mockResolvedValue(new Response('boom', { status: 500 }))
  const err = await satApi.profile().catch(e => e)
  expect(err).toBeInstanceOf(SatApiError)
  expect(err.status).toBe(500)
})

it('uploads a bank PDF as multipart', async () => {
  apiFetch.mockResolvedValue(json({ job_id: 'j1' }))
  await satApi.startBankImport(new File(['%PDF'], 'bank.pdf'), true)
  const [url, init] = apiFetch.mock.calls[0]
  expect(url).toBe('/api/sat/bank/import/start?confirmed_opus=true')
  expect(init.body).toBeInstanceOf(FormData)
})
