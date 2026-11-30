import React from 'react'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { beforeEach, expect, it, vi } from 'vitest'

const api = vi.hoisted(() => ({ skillMap: vi.fn(), generateQuestions: vi.fn() }))
vi.mock('@/features/sat/api', async () => {
  const actual = await vi.importActual<typeof import('@/features/sat/api')>('@/features/sat/api')
  return { ...actual, satApi: { ...actual.satApi, ...api } }
})
import { BankGenerator } from '@/features/sat/bank/BankGenerator'
import { QuestionCard } from '@/features/sat/practice/QuestionCard'

beforeEach(() => {
  Object.values(api).forEach(fn => fn.mockReset())
  api.skillMap.mockResolvedValue({ skills: [{ id: 'fi', name: 'Financial Analysis', domain: 'Finance', n: 0, accuracy: 0, confidence: 0 }, { id: 'rm', name: 'Risk Management', domain: 'Finance', n: 0, accuracy: 0, confidence: 0 }] })
})

it('asks the tutor for questions in the chosen area and says what was added', async () => {
  api.generateQuestions.mockResolvedValue({ added: 4, ids: ['a'], problems: ['one broken'] })
  render(<BankGenerator />)
  fireEvent.change(await screen.findByLabelText('Exam area'), { target: { value: 'rm' } })
  fireEvent.click(screen.getByRole('button', { name: 'Make questions' }))
  await waitFor(() => expect(api.generateQuestions).toHaveBeenCalledWith('rm', 5))
  expect(await screen.findByRole('status')).toHaveTextContent('Added 4 new questions.')
  expect(screen.getByRole('status')).toHaveTextContent('1 the tutor wrote were thrown out')
})

it('labels a question the tutor wrote as AI-made, and official ones are not labelled', () => {
  const base = { id: 'q', skill_id: 'fi', kind: 'mcq', difficulty: 'easy', stem_latex: 'Stem', domain_name: 'Finance', skill_name: 'Financial Analysis', choices: [{ label: 'A', text_latex: 'a' }, { label: 'B', text_latex: 'b' }] } as never
  const { rerender } = render(<QuestionCard question={{ ...(base as object), generated: true } as never} onSubmit={() => undefined} />)
  expect(screen.getByText('AI-made')).toBeInTheDocument()
  rerender(<QuestionCard question={base} onSubmit={() => undefined} />)
  expect(screen.queryByText('AI-made')).toBeNull()
})
