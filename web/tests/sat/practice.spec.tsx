import React from 'react'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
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
}))
vi.mock('@/features/sat/api', async () => {
  const actual = await vi.importActual<typeof import('@/features/sat/api')>('@/features/sat/api')
  return { ...actual, satApi: api }
})

import { SatApiError } from '@/features/sat/api'
import { PracticeSession } from '@/features/sat/practice/PracticeSession'

initI18n('en')

const question = (id = 'q1') => ({
  id,
  skill_id: 'linear-functions',
  kind: 'mcq' as const,
  difficulty: 'easy' as const,
  stem_latex: 'Solve $x+1=2$.',
  choices: ['A', 'B', 'C', 'D'].map(label => ({ label, text_latex: `option ${label}` })),
})

beforeEach(() => {
  Object.values(api).forEach(fn => fn.mockReset())
  api.next.mockResolvedValue(question())
  api.answer.mockResolvedValue({ correct: false, correct_answer: 'B' })
  api.explain.mockResolvedValue({ text: 'Because x is 1.', model: 'haiku', cached: false })
})

async function answerWith(label: string) {
  await screen.findByText(/option A/)
  fireEvent.click(screen.getByLabelText(new RegExp(`option ${label}`)))
  fireEvent.click(screen.getByRole('button', { name: 'Submit' }))
  await screen.findByText(/Correct answer: B/)
}

it('does not request an explanation until asked', async () => {
  render(<PracticeSession mode="practice" />)
  await answerWith('A')
  expect(api.explain).not.toHaveBeenCalled()
  expect(api.answer).toHaveBeenCalledWith(
    expect.objectContaining({ question_id: 'q1', answer: 'A' })
  )
})

it('shows the correct answer after answering', async () => {
  render(<PracticeSession mode="practice" />)
  await answerWith('A')
  expect(screen.getByText('Wrong')).toBeInTheDocument()
})

it('asks once for a standard explanation and reuses it', async () => {
  render(<PracticeSession mode="practice" />)
  await answerWith('A')
  fireEvent.click(screen.getByRole('button', { name: 'Explain' }))
  await screen.findByText(/Because x is 1/)
  expect(screen.queryByRole('button', { name: 'Explain' })).toBeNull()
  expect(api.explain).toHaveBeenCalledTimes(1)
  expect(api.explain).toHaveBeenCalledWith({ question_id: 'q1', answer: 'A', deep: false })
})

it('asks before using Opus and only then calls with confirmed', async () => {
  render(<PracticeSession mode="practice" />)
  await answerWith('A')
  fireEvent.click(screen.getByRole('button', { name: 'Explain deeper' }))
  expect(await screen.findByRole('dialog')).toBeInTheDocument()
  expect(api.explain).not.toHaveBeenCalled()
  fireEvent.click(screen.getByRole('button', { name: 'Continue with Opus' }))
  await waitFor(() =>
    expect(api.explain).toHaveBeenCalledWith({
      question_id: 'q1',
      answer: 'A',
      deep: true,
      confirmed: true,
    })
  )
})

it('cancelling the Opus dialog calls nothing', async () => {
  render(<PracticeSession mode="practice" />)
  await answerWith('A')
  fireEvent.click(screen.getByRole('button', { name: 'Explain deeper' }))
  fireEvent.click(await screen.findByRole('button', { name: 'Cancel' }))
  expect(api.explain).not.toHaveBeenCalled()
  expect(screen.queryByRole('dialog')).toBeNull()
})

it('shows the server hint when Claude is not signed in', async () => {
  api.explain.mockRejectedValue(
    new SatApiError('not_logged_in', 'Run claude and enter /login', 503)
  )
  render(<PracticeSession mode="practice" />)
  await answerWith('A')
  fireEvent.click(screen.getByRole('button', { name: 'Explain' }))
  expect(await screen.findByRole('alert')).toHaveTextContent('Run claude and enter /login')
})

it('points at the bank page when the bank is empty', async () => {
  api.next.mockRejectedValue(new SatApiError('bank_empty', 'No questions yet.', 404))
  render(<PracticeSession mode="practice" />)
  expect(await screen.findByRole('alert')).toHaveTextContent('No questions yet.')
  expect(screen.getByRole('link', { name: 'Open the question bank' })).toHaveAttribute(
    'href',
    '/sat/bank'
  )
})

it('walks the diagnostic and reports when it finishes', async () => {
  api.diagnostic.mockResolvedValue({
    questions: [question('d1'), question('d2')],
    missing_skills: [],
  })
  const done = vi.fn()
  render(<PracticeSession mode="diagnostic" onFinish={done} />)
  await screen.findByText('Question 1 of 2')
  fireEvent.click(screen.getByLabelText(/option A/))
  fireEvent.click(screen.getByRole('button', { name: 'Submit' }))
  await screen.findByText(/Correct answer: B/)
  fireEvent.click(screen.getByRole('button', { name: 'Next question' }))
  await screen.findByText('Question 2 of 2')
  fireEvent.click(screen.getByLabelText(/option A/))
  fireEvent.click(screen.getByRole('button', { name: 'Submit' }))
  await screen.findByText(/Correct answer: B/)
  fireEvent.click(screen.getByRole('button', { name: 'Finish' }))
  expect(done).toHaveBeenCalledTimes(1)
})

it('shows a passage beside the question when it has one, and no math tools', async () => {
  api.next.mockResolvedValue({ ...question(), passage_latex: 'The old lighthouse stood alone.' })
  render(<PracticeSession mode="practice" />)
  expect(await screen.findByText(/old lighthouse/)).toBeInTheDocument()
  expect(screen.queryByRole('button', { name: 'Calculator' })).toBeNull()
  expect(screen.queryByRole('button', { name: 'Reference' })).toBeNull()
})

it('lets the student cross out and restore an answer choice', async () => {
  render(<PracticeSession mode="practice" />)
  await screen.findByText(/option A/)
  expect(screen.queryByRole('button', { name: 'Eliminate choice B' })).toBeNull()
  fireEvent.click(screen.getByRole('button', { name: 'Eliminate answers' }))
  fireEvent.click(screen.getByRole('button', { name: 'Eliminate choice B' }))
  expect(screen.getByRole('button', { name: 'Restore choice B' })).toBeInTheDocument()
  fireEvent.click(screen.getByRole('button', { name: 'Restore choice B' }))
  expect(screen.getByRole('button', { name: 'Eliminate choice B' })).toBeInTheDocument()
})

it('shows the official explanation free after answering, and loads a picture question as an image', async () => {
  api.next.mockResolvedValue({
    ...question('cb-1'),
    image: true,
    section: 'math',
    stem_latex: '',
    choices: ['A', 'B', 'C', 'D'].map(label => ({ label, text_latex: '' })),
  })
  api.answer.mockResolvedValue({
    correct: false,
    correct_answer: 'B',
    rationale_text: 'Choice B is correct because x is 1.',
    rationale_image: false,
  })
  render(<PracticeSession mode="practice" />)
  const picture = await screen.findByAltText('Question')
  expect(picture).toHaveAttribute('src', '/api/sat/bank/image/cb-1/question')
  fireEvent.click(screen.getByLabelText(/B/, { selector: 'input' }))
  fireEvent.click(screen.getByRole('button', { name: 'Submit' }))
  expect(await screen.findByLabelText('Official explanation')).toHaveTextContent(
    'Choice B is correct because x is 1.'
  )
  expect(api.explain).not.toHaveBeenCalled()
})
