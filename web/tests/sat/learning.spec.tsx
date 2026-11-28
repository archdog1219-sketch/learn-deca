import React from 'react'
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { beforeEach, expect, it, vi } from 'vitest'
import SimpleMarkdownRenderer from '@/components/common/SimpleMarkdownRenderer'
import type { MarkdownRendererProps } from '@/components/common/markdown-renderer-types'
import { initI18n } from '@/i18n/init'

vi.mock('next/dynamic', () => ({
  default: () => (props: MarkdownRendererProps) => <SimpleMarkdownRenderer {...props} />,
}))

const api = vi.hoisted(() => ({
  next: vi.fn(),
  diagnostic: vi.fn(),
  answer: vi.fn(),
  explain: vi.fn(),
  tagMistake: vi.fn(),
  mistakes: vi.fn(),
  mastery: vi.fn(),
  skipDomain: vi.fn(),
  unskipDomain: vi.fn(),
  profile: vi.fn(),
  updateProfile: vi.fn(),
}))
vi.mock('@/features/sat/api', async () => {
  const actual = await vi.importActual<typeof import('@/features/sat/api')>('@/features/sat/api')
  return { ...actual, satApi: api }
})

import { PracticeSession } from '@/features/sat/practice/PracticeSession'
import { StylePicker } from '@/features/sat/practice/StylePicker'
import { MistakePanel } from '@/features/sat/home/MistakePanel'

initI18n('en')

const question = {
  id: 'q1', skill_id: 'linear-functions', kind: 'mcq' as const, difficulty: 'easy' as const,
  stem_latex: 'Solve $x+1=2$.',
  choices: ['A', 'B', 'C', 'D'].map(label => ({ label, text_latex: `option ${label}` })),
}

beforeEach(() => {
  Object.values(api).forEach(fn => fn.mockReset())
  api.next.mockResolvedValue(question)
  api.answer.mockResolvedValue({ attempt_id: 'att1', correct: false, correct_answer: 'B' })
  api.tagMistake.mockResolvedValue({ ok: true })
  api.skipDomain.mockResolvedValue({ ok: true })
})

it('a wrong answer asks why, saves the reason, and a right answer does not ask', async () => {
  render(<PracticeSession mode="practice" />)
  await screen.findByText(/option A/)
  fireEvent.click(screen.getByLabelText(/option A/))
  fireEvent.click(screen.getByRole('button', { name: 'Submit' }))
  fireEvent.click(await screen.findByRole('button', { name: 'Misread the question' }))
  await waitFor(() => expect(api.tagMistake).toHaveBeenCalledWith('att1', 'misread'))
  expect(await screen.findByText(/Saved/)).toBeTruthy()
})

it('no reason is asked for after a correct answer', async () => {
  api.answer.mockResolvedValue({ attempt_id: 'att2', correct: true, correct_answer: 'B' })
  render(<PracticeSession mode="practice" />)
  await screen.findByText(/option A/)
  fireEvent.click(screen.getByLabelText(/option B/))
  fireEvent.click(screen.getByRole('button', { name: 'Submit' }))
  await screen.findByText('Correct')
  expect(screen.queryByRole('button', { name: 'Misread the question' })).toBeNull()
})

it('the chosen area is sent with every request for a question, and the screen hears about each answer', async () => {
  const onAnswered = vi.fn()
  render(<PracticeSession mode="practice" domainId="algebra" onAnswered={onAnswered} />)
  await screen.findByText(/option A/)
  expect(api.next).toHaveBeenCalledWith(expect.objectContaining({ domain_id: 'algebra' }))
  fireEvent.click(screen.getByLabelText(/option A/))
  fireEvent.click(screen.getByRole('button', { name: 'Submit' }))
  await waitFor(() => expect(onAnswered).toHaveBeenCalled())
})

it('the style picker shows the saved style and saves a new one', async () => {
  api.profile.mockResolvedValue({
    tutor_style: 'coach',
    styles: { coach: { label: 'Coach', blurb: 'Direct.' }, buddy: { label: 'Study buddy', blurb: 'Curious.' } },
  })
  api.updateProfile.mockResolvedValue({})
  render(<StylePicker />)
  const select = (await screen.findByLabelText('Tutor style')) as HTMLSelectElement
  expect(select.value).toBe('coach')
  await act(async () => {
    fireEvent.change(select, { target: { value: 'buddy' } })
  })
  expect(api.updateProfile).toHaveBeenCalledWith({ tutor_style: 'buddy' })
})

it('the mistake panel turns reasons into counts and nudges when misses are untagged', async () => {
  api.mistakes.mockResolvedValue({
    by_reason: { careless: 4, concept: 2 },
    by_domain: { Algebra: { careless: 4 } },
    untagged: 3,
    reasons: { careless: 'Careless slip', concept: "Didn't know the concept" },
  })
  render(<MistakePanel />)
  expect(await screen.findByText('Careless slip')).toBeTruthy()
  expect(screen.getByText('4')).toBeTruthy()
  expect(screen.getByText(/3 misses have no reason yet/)).toBeTruthy()
})
