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
  chat: vi.fn(),
  tagMistake: vi.fn(),
}))
vi.mock('@/features/sat/api', async () => {
  const actual = await vi.importActual<typeof import('@/features/sat/api')>('@/features/sat/api')
  return { ...actual, satApi: api }
})

import { SatApiError } from '@/features/sat/api'
import { PracticeSession } from '@/features/sat/practice/PracticeSession'

initI18n('en')

const question = {
  id: 'q1', skill_id: 'linear-functions', kind: 'mcq' as const, difficulty: 'easy' as const,
  stem_latex: 'Solve $x+1=2$.',
  choices: ['A', 'B', 'C', 'D'].map(label => ({ label, text_latex: `option ${label}` })),
}

beforeEach(() => {
  Object.values(api).forEach(fn => fn.mockReset())
  api.next.mockResolvedValue(question)
  api.answer.mockResolvedValue({ attempt_id: 'a1', correct: false, correct_answer: 'B' })
  api.explain.mockResolvedValue({ text: 'Subtract 1 from both sides.', model: 'haiku', cached: false })
  api.chat.mockResolvedValue({ text: 'Adding would make it bigger.', model: 'sonnet' })
})

async function answerAndExplain(pick = 'A') {
  await screen.findByText(/option A/)
  fireEvent.click(screen.getByLabelText(new RegExp(`option ${pick}`)))
  fireEvent.click(screen.getByRole('button', { name: 'Submit' }))
  await screen.findByText(/Correct answer: B/)
  fireEvent.click(screen.getByRole('button', { name: 'Explain' }))
  await screen.findByText(/Subtract 1/)
}

it('shows Wrong in red and Correct in green', async () => {
  const { unmount } = render(<PracticeSession mode="practice" />)
  await screen.findByText(/option A/)
  fireEvent.click(screen.getByLabelText(/option A/))
  fireEvent.click(screen.getByRole('button', { name: 'Submit' }))
  expect(await screen.findByText('Wrong')).toHaveClass('text-red-600')
  unmount()
  api.answer.mockResolvedValue({ attempt_id: 'a2', correct: true, correct_answer: 'B' })
  render(<PracticeSession mode="practice" />)
  await screen.findByText(/option A/)
  fireEvent.click(screen.getByLabelText(/option B/))
  fireEvent.click(screen.getByRole('button', { name: 'Submit' }))
  expect(await screen.findByText('Correct')).toHaveClass('text-green-600')
})

it('opens a follow-up chat under the explanation, not before', async () => {
  render(<PracticeSession mode="practice" />)
  await screen.findByText(/option A/)
  fireEvent.click(screen.getByLabelText(/option A/))
  fireEvent.click(screen.getByRole('button', { name: 'Submit' }))
  await screen.findByText(/Correct answer: B/)
  expect(screen.queryByLabelText('Ask a follow-up question')).toBeNull()
  fireEvent.click(screen.getByRole('button', { name: 'Explain' }))
  await screen.findByText(/Subtract 1/)
  expect(screen.getByLabelText('Ask a follow-up question')).toBeInTheDocument()
})

it('sends the question, answer, explanation and earlier turns with each follow-up', async () => {
  render(<PracticeSession mode="practice" />)
  await answerAndExplain()
  const box = screen.getByLabelText('Ask a follow-up question')
  fireEvent.change(box, { target: { value: 'Why not add?' } })
  fireEvent.click(screen.getByRole('button', { name: 'Send' }))
  await screen.findByText(/Adding would make it bigger/)
  expect(api.chat).toHaveBeenCalledWith({
    question_id: 'q1', answer: 'A', explanation: 'Subtract 1 from both sides.', history: [], message: 'Why not add?',
  })
  expect(screen.getByText('Why not add?')).toBeInTheDocument()
  expect((box as HTMLTextAreaElement).value).toBe('')

  api.chat.mockResolvedValue({ text: 'Sure.', model: 'sonnet' })
  fireEvent.change(box, { target: { value: 'ok thanks' } })
  fireEvent.click(screen.getByRole('button', { name: 'Send' }))
  await screen.findByText('Sure.')
  expect(api.chat).toHaveBeenLastCalledWith(
    expect.objectContaining({
      message: 'ok thanks',
      history: [
        { role: 'user', content: 'Why not add?' },
        { role: 'assistant', content: 'Adding would make it bigger.' },
      ],
    })
  )
})

it('does not send a blank follow-up', async () => {
  render(<PracticeSession mode="practice" />)
  await answerAndExplain()
  expect(screen.getByRole('button', { name: 'Send' })).toBeDisabled()
  fireEvent.change(screen.getByLabelText('Ask a follow-up question'), { target: { value: '   ' } })
  expect(screen.getByRole('button', { name: 'Send' })).toBeDisabled()
  expect(api.chat).not.toHaveBeenCalled()
})

it('shows why a follow-up failed and keeps what the student typed', async () => {
  api.chat.mockRejectedValue(new SatApiError('usage_limit', 'Claude usage limit reached', 503))
  render(<PracticeSession mode="practice" />)
  await answerAndExplain()
  const box = screen.getByLabelText('Ask a follow-up question') as HTMLTextAreaElement
  fireEvent.change(box, { target: { value: 'Why?' } })
  fireEvent.click(screen.getByRole('button', { name: 'Send' }))
  expect(await screen.findByText(/usage limit reached/)).toBeInTheDocument()
  expect(box.value).toBe('Why?')
})

it('starts with a clean chat on the next question', async () => {
  render(<PracticeSession mode="practice" />)
  await answerAndExplain()
  fireEvent.change(screen.getByLabelText('Ask a follow-up question'), { target: { value: 'Why not add?' } })
  fireEvent.click(screen.getByRole('button', { name: 'Send' }))
  await screen.findByText(/Adding would make it bigger/)
  api.next.mockResolvedValue({ ...question, id: 'q2' })
  fireEvent.click(screen.getByRole('button', { name: 'Next question' }))
  await waitFor(() => expect(screen.queryByText(/Adding would make it bigger/)).toBeNull())
  expect(screen.queryByLabelText('Ask a follow-up question')).toBeNull()
})

it('tells the server which path the roadmap is on', async () => {
  render(<PracticeSession mode="practice" track="finance" domainId="algebra" />)
  await screen.findByText(/option A/)
  expect(api.next).toHaveBeenLastCalledWith(expect.objectContaining({ track: 'finance', domain_id: 'algebra' }))
})

it('scrolls the result into view as soon as an answer is graded', async () => {
  const scroll = vi.fn()
  Element.prototype.scrollIntoView = scroll
  render(<PracticeSession mode="practice" />)
  await screen.findByText(/option A/)
  expect(scroll).not.toHaveBeenCalled()
  fireEvent.click(screen.getByLabelText(/option A/))
  fireEvent.click(screen.getByRole('button', { name: 'Submit' }))
  await screen.findByText('Wrong')
  expect(scroll).toHaveBeenCalledTimes(1)
})

it('"I don\'t know" records a miss, shows the answer, and opens the explanation and chat by itself', async () => {
  render(<PracticeSession mode="practice" />)
  await screen.findByText(/option A/)
  fireEvent.click(screen.getByRole('button', { name: "I don't know" }))   // no choice picked
  await screen.findByText(/Correct answer: B/)
  expect(api.answer).toHaveBeenCalledWith(expect.objectContaining({ question_id: 'q1', answer: 'IDK' }))
  expect(screen.getByText("Let's learn this one")).toBeInTheDocument()
  await screen.findByText(/Subtract 1/)                                   // explained without asking
  expect(api.explain).toHaveBeenCalledWith({ question_id: 'q1', answer: 'IDK', deep: false })
  expect(screen.getByLabelText('Ask a follow-up question')).toBeInTheDocument()
})

it('the I-don\'t-know button is gone once the question is answered', async () => {
  render(<PracticeSession mode="practice" />)
  await screen.findByText(/option A/)
  fireEvent.click(screen.getByLabelText(/option A/))
  fireEvent.click(screen.getByRole('button', { name: 'Submit' }))
  await screen.findByText('Wrong')
  expect(screen.getByRole('button', { name: "I don't know" })).toBeDisabled()
})
