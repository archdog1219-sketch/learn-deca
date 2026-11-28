import React from 'react'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { beforeEach, expect, it, vi } from 'vitest'
import { initI18n } from '@/i18n/init'

const api = vi.hoisted(() => ({ caseNew: vi.fn(), caseReview: vi.fn() }))
vi.mock('@/features/sat/api', async () => {
  const actual = await vi.importActual<typeof import('@/features/sat/api')>('@/features/sat/api')
  return { ...actual, satApi: api }
})

import { SatApiError } from '@/features/sat/api'
import { CaseCoach } from '@/features/sat/case/CaseCoach'

initI18n('en')

const CASE = {
  title: 'Riverbend Credit Union', scenario: 'You advise a credit union that is losing young members.',
  issues: ['Young members leave for apps'], tasks: ['Recommend a plan', 'Explain the risk'], areas: ['fi'],
}
const REVIEW = {
  scores: [{ criterion: 'Understands the case', score: 4, comment: 'You named the main issue.' }],
  strengths: ['Clear recommendation'], improvements: ['Add numbers'], outline: 'State the problem, then options.',
}

beforeEach(() => {
  Object.values(api).forEach(fn => fn.mockReset())
  api.caseNew.mockResolvedValue(CASE)
  api.caseReview.mockResolvedValue(REVIEW)
})

async function open() {
  render(<CaseCoach />)
  fireEvent.click(screen.getByRole('button', { name: 'Get a case' }))
  await screen.findByText('Riverbend Credit Union')
}

it('starts with one clear action and no case', () => {
  render(<CaseCoach />)
  expect(screen.getByRole('button', { name: 'Get a case' })).toBeInTheDocument()
  expect(screen.queryByLabelText('Your recommendation')).toBeNull()
})

it('shows the scenario and what to recommend, and keeps the issues hidden until asked', async () => {
  await open()
  expect(screen.getByText(/losing young members/)).toBeInTheDocument()
  expect(screen.getByText('Recommend a plan')).toBeInTheDocument()
  expect(screen.queryByText('Young members leave for apps')).toBeNull()
  fireEvent.click(screen.getByRole('button', { name: 'Show what a strong team would spot' }))
  expect(screen.getByText('Young members leave for apps')).toBeInTheDocument()
})

it('passes an optional theme to the new case', async () => {
  render(<CaseCoach />)
  fireEvent.change(screen.getByLabelText('Theme (optional)'), { target: { value: 'insurance' } })
  fireEvent.click(screen.getByRole('button', { name: 'Get a case' }))
  await screen.findByText('Riverbend Credit Union')
  expect(api.caseNew).toHaveBeenCalledWith('insurance')
})

it('will not ask for feedback on an empty response', async () => {
  await open()
  expect(screen.getByRole('button', { name: 'Get feedback' })).toBeDisabled()
  fireEvent.change(screen.getByLabelText('Your recommendation'), { target: { value: '   ' } })
  expect(screen.getByRole('button', { name: 'Get feedback' })).toBeDisabled()
})

it('sends the case and the response and shows scores, strengths, fixes and an outline', async () => {
  await open()
  fireEvent.change(screen.getByLabelText('Your recommendation'), { target: { value: 'Launch an app and extend hours.' } })
  fireEvent.click(screen.getByRole('button', { name: 'Get feedback' }))
  expect(await screen.findByText('Understands the case')).toBeInTheDocument()
  expect(api.caseReview).toHaveBeenCalledWith(CASE, 'Launch an app and extend hours.')
  expect(screen.getByText('4 / 5')).toBeInTheDocument()
  expect(screen.getByText('You named the main issue.')).toBeInTheDocument()
  expect(screen.getByText('Clear recommendation')).toBeInTheDocument()
  expect(screen.getByText('Add numbers')).toBeInTheDocument()
  expect(screen.getByText('State the problem, then options.')).toBeInTheDocument()
})

it('shows why a case or a review could not be made and keeps the written plan', async () => {
  api.caseNew.mockRejectedValueOnce(new SatApiError('usage_limit', 'Claude usage limit reached', 503))
  render(<CaseCoach />)
  fireEvent.click(screen.getByRole('button', { name: 'Get a case' }))
  expect(await screen.findByText(/usage limit reached/)).toBeInTheDocument()
  fireEvent.click(screen.getByRole('button', { name: 'Get a case' }))
  await screen.findByText('Riverbend Credit Union')
  api.caseReview.mockRejectedValueOnce(new SatApiError('case_parse_failed', 'The reply was not in the expected format. Try again.', 502))
  const box = screen.getByLabelText('Your recommendation') as HTMLTextAreaElement
  fireEvent.change(box, { target: { value: 'My plan' } })
  fireEvent.click(screen.getByRole('button', { name: 'Get feedback' }))
  expect(await screen.findByText(/Try again/)).toBeInTheDocument()
  expect(box.value).toBe('My plan')
})

it('a new case clears the old plan and feedback', async () => {
  await open()
  fireEvent.change(screen.getByLabelText('Your recommendation'), { target: { value: 'A plan' } })
  fireEvent.click(screen.getByRole('button', { name: 'Get feedback' }))
  await screen.findByText('Understands the case')
  api.caseNew.mockResolvedValue({ ...CASE, title: 'Second case' })
  fireEvent.click(screen.getByRole('button', { name: 'New case' }))
  await screen.findByText('Second case')
  await waitFor(() => expect(screen.queryByText('Understands the case')).toBeNull())
  expect((screen.getByLabelText('Your recommendation') as HTMLTextAreaElement).value).toBe('')
})
