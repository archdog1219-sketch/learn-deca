import React from 'react'
import { render, screen, waitFor } from '@testing-library/react'
import { beforeEach, expect, it, vi } from 'vitest'

const api = vi.hoisted(() => ({ reviewSummary: vi.fn(), reviewNext: vi.fn() }))
vi.mock('@/features/sat/api', async () => {
  const actual = await vi.importActual<typeof import('@/features/sat/api')>('@/features/sat/api')
  return { ...actual, satApi: { ...actual.satApi, ...api } }
})
import { SatApiError } from '@/features/sat/api'
import { ReviewLink } from '@/features/sat/ReviewLink'
import { PracticeSession } from '@/features/sat/practice/PracticeSession'

beforeEach(() => Object.values(api).forEach(fn => fn.mockReset()))

it('the nav link shows how many misses are waiting', async () => {
  api.reviewSummary.mockResolvedValue({ open: 3 })
  render(<ReviewLink />)
  expect(await screen.findByRole('link', { name: 'Review misses (3)' })).toHaveAttribute('href', '/sat/review')
})

it('review mode asks for missed questions and, when there are none, says so kindly', async () => {
  api.reviewNext.mockRejectedValue(new SatApiError('nothing_to_review', 'Nothing to review: you have no missed questions waiting.', 404))
  render(<PracticeSession mode="practice" review />)
  await waitFor(() => expect(api.reviewNext).toHaveBeenCalledWith([]))
  expect(await screen.findByRole('alert')).toHaveTextContent('Nothing to review')
  expect(screen.getByRole('link', { name: 'Back to practice' })).toHaveAttribute('href', '/sat/practice')
})
