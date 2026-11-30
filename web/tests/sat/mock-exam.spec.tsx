import React from 'react'
import { act, fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import SimpleMarkdownRenderer from '@/components/common/SimpleMarkdownRenderer'
import type { MarkdownRendererProps } from '@/components/common/markdown-renderer-types'
import { initI18n } from '@/i18n/init'

vi.mock('next/dynamic', () => ({
  default: () => (props: MarkdownRendererProps) => <SimpleMarkdownRenderer {...props} />,
}))

const api = vi.hoisted(() => ({ mockStart: vi.fn(), mockSubmit: vi.fn(), mockHistory: vi.fn(), explain: vi.fn() }))
vi.mock('@/features/sat/api', async () => {
  const actual = await vi.importActual<typeof import('@/features/sat/api')>('@/features/sat/api')
  return { ...actual, satApi: api }
})

import { MockExam } from '@/features/sat/mock/MockExam'

initI18n('en')

const q = (id: string, stem: string) => ({
  id, skill_id: 'fi', kind: 'mcq' as const, difficulty: null, stem_latex: stem,
  choices: ['A', 'B', 'C', 'D'].map(label => ({ label, text_latex: `${id} option ${label}` })),
})
const EXAM = { n: 3, minutes: 90, questions: [q('a', 'First stem'), q('b', 'Second stem'), q('c', 'Third stem')] }
const RESULT = {
  correct: 1, n: 3, percent: 33, seconds_used: 125,
  by_area: [{ skill_id: 'fi', name: 'Financial Analysis', correct: 1, n: 2 }, { skill_id: 'pd', name: 'Professional Development', correct: 0, n: 1 }],
  misses: [{ question_id: 'b', correct_answer: 'C', student_answer: 'A' }, { question_id: 'c', correct_answer: 'D', student_answer: null }],
}

beforeEach(() => {
  vi.useFakeTimers({ shouldAdvanceTime: true })
  Object.values(api).forEach(fn => fn.mockReset())
  api.mockHistory.mockResolvedValue({ exams: [] })
  api.mockStart.mockResolvedValue(EXAM)
  api.mockSubmit.mockResolvedValue(RESULT)
})
afterEach(() => vi.useRealTimers())

async function begin() {
  render(<MockExam />)
  fireEvent.click(await screen.findByRole('button', { name: 'Start mock exam' }))
  await screen.findByText('First stem')
}
const pick = (text: RegExp) => fireEvent.click(screen.getByLabelText(text))

it('shows past mock exams on the start screen and asks for the time limit', async () => {
  api.mockHistory.mockResolvedValue({ exams: [{ taken_at: 1, correct: 62, n: 100, seconds: 3060, percent: 62, by_area: [] }] })
  render(<MockExam />)
  expect(await screen.findByText(/62% \(62 of 100\)/)).toBeInTheDocument()
  expect(screen.getByLabelText('Time limit (minutes)')).toHaveValue(90)
})

it('starts with the chosen time limit and counts down', async () => {
  api.mockStart.mockResolvedValue({ ...EXAM, minutes: 60 })     // the server echoes the limit it was asked for
  render(<MockExam />)
  fireEvent.change(await screen.findByLabelText('Time limit (minutes)'), { target: { value: '60' } })
  fireEvent.click(screen.getByRole('button', { name: 'Start mock exam' }))
  await screen.findByText('First stem')
  expect(api.mockStart).toHaveBeenCalledWith({ minutes: 60 })
  expect(screen.getByRole('timer')).toHaveTextContent('60:00')
  await act(async () => { await vi.advanceTimersByTimeAsync(65_000) })
  expect(screen.getByRole('timer')).toHaveTextContent('58:5')
})

it('gives no feedback while answering, and tracks answered and flagged questions', async () => {
  await begin()
  expect(screen.getByText('Answered 0 of 3')).toBeInTheDocument()
  pick(/a option B/)
  expect(screen.getByText('Answered 1 of 3')).toBeInTheDocument()
  expect(screen.queryByText(/Correct|Wrong/)).toBeNull()
  fireEvent.click(screen.getByRole('button', { name: 'Flag for review' }))
  expect(screen.getByRole('button', { name: 'Question 1' })).toHaveAttribute('data-state', expect.stringContaining('flagged'))
  expect(screen.getByRole('button', { name: 'Question 1' })).toHaveAttribute('data-state', expect.stringContaining('answered'))
})

it('moves between questions with the numbers and Next/Previous and keeps each answer', async () => {
  await begin()
  pick(/a option B/)
  fireEvent.click(screen.getByRole('button', { name: 'Next' }))
  await screen.findByText('Second stem')
  pick(/b option C/)
  fireEvent.click(screen.getByRole('button', { name: 'Question 1' }))
  await screen.findByText('First stem')
  expect(screen.getByRole('radio', { name: /a option B/ })).toBeChecked()
  fireEvent.click(screen.getByRole('button', { name: 'Question 2' }))
  expect(await screen.findByRole('radio', { name: /b option C/ })).toBeChecked()
  fireEvent.click(screen.getByRole('button', { name: 'Previous' }))
  await screen.findByText('First stem')
})

it('lets you change an answer', async () => {
  await begin()
  pick(/a option A/)
  pick(/a option D/)
  expect(screen.getByRole('radio', { name: /a option D/ })).toBeChecked()
  expect(screen.getByText('Answered 1 of 3')).toBeInTheDocument()
})

it('warns about unanswered questions before submitting, and keep working returns', async () => {
  await begin()
  pick(/a option B/)
  fireEvent.click(screen.getByRole('button', { name: 'Submit exam' }))
  expect(screen.getByText(/2 questions are unanswered/)).toBeInTheDocument()
  fireEvent.click(screen.getByRole('button', { name: 'Keep working' }))
  expect(screen.queryByText(/unanswered/)).toBeNull()
  expect(api.mockSubmit).not.toHaveBeenCalled()
})

it('submits every question, blanks as null, with the time used', async () => {
  await begin()
  pick(/a option B/)
  await act(async () => { vi.advanceTimersByTime(125_000) })
  fireEvent.click(screen.getByRole('button', { name: 'Submit exam' }))
  await act(async () => { fireEvent.click(screen.getByRole('button', { name: 'Submit' })) })
  expect(api.mockSubmit).toHaveBeenCalledTimes(1)
  const [answers, seconds] = api.mockSubmit.mock.calls[0]
  expect(answers.map((a: { question_id: string; answer: string | null }) => [a.question_id, a.answer])).toEqual([['a', 'B'], ['b', null], ['c', null]])
  expect(seconds).toBeGreaterThanOrEqual(125)
})

it('submits by itself when the time runs out', async () => {
  render(<MockExam />)
  api.mockStart.mockResolvedValue({ ...EXAM, minutes: 5 })
  fireEvent.click(await screen.findByRole('button', { name: 'Start mock exam' }))
  await screen.findByText('First stem')
  await act(async () => { vi.advanceTimersByTime(5 * 60_000 + 2_000) })
  expect(api.mockSubmit).toHaveBeenCalledTimes(1)
  expect(await screen.findByText('Your score')).toBeInTheDocument()
})

it('shows the score, each area worst first, and every miss with the right answer', async () => {
  await begin()
  fireEvent.click(screen.getByRole('button', { name: 'Submit exam' }))
  await act(async () => { fireEvent.click(screen.getByRole('button', { name: 'Submit' })) })
  expect(await screen.findByText('1 of 3 — 33%')).toBeInTheDocument()
  expect(screen.getByText('Time used: 2 min 5 s')).toBeInTheDocument()
  const areas = screen.getAllByTestId('area-row').map(r => r.textContent)
  expect(areas[0]).toContain('Professional Development')
  expect(areas[0]).toContain('0 of 1')
  expect(areas[1]).toContain('Financial Analysis')
  // The wrong answers come first; the skipped ones are one click away, so a mostly blank exam is not a wall of "skipped".
  let misses = Array.from(screen.getByRole('list', { name: 'Missed questions' }).children) as HTMLElement[]
  expect(misses).toHaveLength(1)
  expect(misses[0]).toHaveTextContent('Second stem')
  expect(misses[0]).toHaveTextContent('Your answer')
  expect(misses[0]).toHaveTextContent('Correct answer')
  fireEvent.click(screen.getByRole('button', { name: /^Skipped \(1\)/ }))
  misses = Array.from(screen.getByRole('list', { name: 'Missed questions' }).children) as HTMLElement[]
  expect(misses).toHaveLength(1)
  expect(misses[0]).toHaveTextContent("You didn't answer this one")
  fireEvent.click(screen.getByRole('button', { name: /^All \(2\)/ }))
  expect(screen.getByRole('list', { name: 'Missed questions' }).children).toHaveLength(2)
  fireEvent.click(screen.getByRole('button', { name: 'Take another mock exam' }))
  expect(await screen.findByRole('button', { name: 'Start mock exam' })).toBeInTheDocument()
})

it('explains a bank that has no questions yet', async () => {
  const { SatApiError } = await import('@/features/sat/api')
  api.mockStart.mockRejectedValue(new SatApiError('bank_empty', 'No questions yet. Import a DECA sample exam in the Question bank.', 404))
  render(<MockExam />)
  fireEvent.click(await screen.findByRole('button', { name: 'Start mock exam' }))
  expect(await screen.findByText(/Import a DECA sample exam/)).toBeInTheDocument()
})


it('a missed question shows every choice with yours and the right one marked, and explains on request', async () => {
  api.explain.mockResolvedValue({ text: 'The trap: you picked the current ratio.', model: 'haiku', cached: false })
  await begin()
  fireEvent.click(screen.getByRole('button', { name: 'Submit exam' }))
  await act(async () => { fireEvent.click(screen.getByRole('button', { name: 'Submit' })) })
  const first = (Array.from((await screen.findByRole('list', { name: 'Missed questions' })).children) as HTMLElement[])[0]
  const choices = within(within(first).getByRole('list', { name: 'Answer choices' })).getAllByRole('listitem')
  expect(choices.length).toBeGreaterThanOrEqual(3)
  expect(choices.find(c => c.getAttribute('data-state') === 'correct')).toHaveTextContent('C.')
  expect(choices.find(c => c.getAttribute('data-state') === 'yours')).toHaveTextContent('A.')
  fireEvent.click(within(first).getByRole('button', { name: 'Explain this one' }))
  expect(await screen.findByText(/you picked the current ratio/)).toBeInTheDocument()
  expect(api.explain).toHaveBeenCalledWith(expect.objectContaining({ answer: 'A', deep: false }))
})

it('opens the submit confirmation above the question so it cannot be missed', async () => {
  await begin()
  fireEvent.click(screen.getByRole('button', { name: 'Submit exam' }))
  const dialog = screen.getByRole('dialog', { name: 'Submit the exam' })
  const card = screen.getByText('Question 1 of 3').closest('div')!.parentElement!
  expect(dialog.compareDocumentPosition(card) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
})
