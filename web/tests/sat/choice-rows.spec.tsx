import React from 'react'
import { fireEvent, render, screen } from '@testing-library/react'
import { expect, it, vi } from 'vitest'
import SimpleMarkdownRenderer from '@/components/common/SimpleMarkdownRenderer'
import type { MarkdownRendererProps } from '@/components/common/markdown-renderer-types'
import { initI18n } from '@/i18n/init'

vi.mock('next/dynamic', () => ({
  default: () => (props: MarkdownRendererProps) => <SimpleMarkdownRenderer {...props} />,
}))

import { QuestionCard } from '@/features/sat/practice/QuestionCard'
import type { PublicQuestion } from '@/features/sat/types'

initI18n('en')

const letters = ['A', 'B', 'C', 'D']
const textQuestion: PublicQuestion = {
  id: 't1', skill_id: 'linear-functions', kind: 'mcq', difficulty: 'easy', stem_latex: 'Solve.',
  choices: letters.map(label => ({ label, text_latex: `option ${label}` })),
}
const pictureRows: PublicQuestion = {
  id: 'p1', skill_id: 'linear-functions', kind: 'mcq', difficulty: 'easy', stem_latex: 'Solve.',
  image: true, choice_images: true,
  choices: letters.map(label => ({ label, text_latex: '' })),
}
const wholePicture: PublicQuestion = { ...pictureRows, id: 'p2', choice_images: false }

it('selects a text answer from anywhere on its row', () => {
  const onSubmit = vi.fn()
  render(<QuestionCard question={textQuestion} onSubmit={onSubmit} />)
  fireEvent.click(screen.getByText('option C'))
  expect(screen.getByRole('radio', { name: /option C/ })).toBeChecked()
  fireEvent.click(screen.getByRole('button', { name: 'Submit' }))
  expect(onSubmit).toHaveBeenCalledWith('C', expect.any(Number))
})

it('shows a picture question as the stem plus four answer rows, not the whole picture and letter tiles', () => {
  render(<QuestionCard question={pictureRows} onSubmit={vi.fn()} />)
  expect(screen.getByAltText('Question')).toHaveAttribute('src', '/api/sat/bank/image/p1/question/stem')
  for (const l of letters)
    expect(screen.getByAltText(`Choice ${l}`)).toHaveAttribute('src', `/api/sat/bank/image/p1/question/${l}`)
  expect(screen.getAllByRole('radio')).toHaveLength(4)
})

it('selects a picture answer by clicking the answer itself', () => {
  const onSubmit = vi.fn()
  render(<QuestionCard question={pictureRows} onSubmit={onSubmit} />)
  fireEvent.click(screen.getByAltText('Choice B'))
  expect(screen.getByRole('radio', { name: /Choice B/ })).toBeChecked()
  fireEvent.click(screen.getByRole('button', { name: 'Submit' }))
  expect(onSubmit).toHaveBeenCalledWith('B', expect.any(Number))
})

it('crosses a whole answer out, picture or text, and brings it back', () => {
  for (const q of [textQuestion, pictureRows]) {
    const { unmount } = render(<QuestionCard question={q} onSubmit={vi.fn()} />)
    fireEvent.click(screen.getByRole('button', { name: 'Eliminate answers' }))
    expect(screen.queryByTestId('strike-B')).toBeNull()
    fireEvent.click(screen.getByRole('button', { name: 'Eliminate choice B' }))
    expect(screen.getByTestId('strike-B')).toBeInTheDocument()
    expect(screen.getByTestId('row-B')).toHaveAttribute('data-eliminated', 'true')
    expect(screen.getByTestId('row-C')).toHaveAttribute('data-eliminated', 'false')
    fireEvent.click(screen.getByRole('button', { name: 'Restore choice B' }))
    expect(screen.queryByTestId('strike-B')).toBeNull()
    unmount()
  }
})

it('an eliminated answer can still be chosen', () => {
  render(<QuestionCard question={textQuestion} onSubmit={vi.fn()} />)
  fireEvent.click(screen.getByRole('button', { name: 'Eliminate answers' }))
  fireEvent.click(screen.getByRole('button', { name: 'Eliminate choice B' }))
  fireEvent.click(screen.getByText('option B'))
  expect(screen.getByRole('radio', { name: /option B/ })).toBeChecked()
})

it('falls back to the whole picture with letter tiles when it cannot be split', () => {
  render(<QuestionCard question={wholePicture} onSubmit={vi.fn()} />)
  expect(screen.getByAltText('Question')).toHaveAttribute('src', '/api/sat/bank/image/p2/question')
  expect(screen.queryByAltText('Choice A')).toBeNull()
  expect(screen.getAllByRole('radio')).toHaveLength(4)
})
