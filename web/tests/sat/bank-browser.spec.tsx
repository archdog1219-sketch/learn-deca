import React from 'react'
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { beforeEach, expect, it, vi } from 'vitest'

const api = vi.hoisted(() => ({ skillMap: vi.fn(), browseBank: vi.fn(), removeQuestion: vi.fn() }))
vi.mock('@/features/sat/api', async () => {
  const actual = await vi.importActual<typeof import('@/features/sat/api')>('@/features/sat/api')
  return { ...actual, satApi: { ...actual.satApi, ...api } }
})
import { BankBrowser } from '@/features/sat/bank/BankBrowser'

const q = (id: string, over = {}) => ({ id, skill_id: 'fi', kind: 'mcq', difficulty: 'easy', stem_latex: `Stem of ${id}`, choices: [], ...over })
beforeEach(() => {
  Object.values(api).forEach(fn => fn.mockReset())
  api.skillMap.mockResolvedValue({ skills: [{ id: 'fi', name: 'Financial Analysis' }] })
  api.browseBank.mockResolvedValue({ total: 2, items: [q('a'), q('b', { generated: true })] })
  api.removeQuestion.mockResolvedValue({ removed: true })
})

it('lists the bank, marks AI-made questions and lets only those be removed', async () => {
  render(<BankBrowser />)
  expect(await screen.findByText('Stem of a')).toBeInTheDocument()
  expect(screen.getByRole('status')).toHaveTextContent('2 questions')
  expect(screen.getAllByRole('button', { name: /^Remove AI-made question/ })).toHaveLength(1)
  fireEvent.click(screen.getByRole('button', { name: /^Remove AI-made question/ }))
  await waitFor(() => expect(api.removeQuestion).toHaveBeenCalledWith('b'))
  expect(screen.queryByText('Stem of b')).toBeNull()
})

it('filters by kind and searches the words after a short pause', async () => {
  render(<BankBrowser />)
  await screen.findByText('Stem of a')
  fireEvent.change(screen.getByLabelText('Kind'), { target: { value: 'ai' } })
  await waitFor(() => expect(api.browseBank).toHaveBeenLastCalledWith(expect.objectContaining({ source: 'ai', offset: 0 })))
  fireEvent.change(screen.getByLabelText('Search the words'), { target: { value: 'ratio' } })
  await waitFor(() => expect(api.browseBank).toHaveBeenLastCalledWith(expect.objectContaining({ q: 'ratio', source: 'ai' })))
})

it('shows more when there are more than one page', async () => {
  api.browseBank.mockResolvedValueOnce({ total: 3, items: [q('a'), q('b')] }).mockResolvedValueOnce({ total: 3, items: [q('c')] })
  render(<BankBrowser />)
  fireEvent.click(await screen.findByRole('button', { name: 'Show more' }))
  expect(await screen.findByText('Stem of c')).toBeInTheDocument()
  expect(api.browseBank).toHaveBeenLastCalledWith(expect.objectContaining({ offset: 2 }))
})
