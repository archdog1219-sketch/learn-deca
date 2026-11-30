import React from 'react'
import { render, screen, waitFor } from '@testing-library/react'
import { beforeEach, expect, it, vi } from 'vitest'

const api = vi.hoisted(() => ({ skillMap: vi.fn() }))
vi.mock('@/features/sat/api', async () => {
  const actual = await vi.importActual<typeof import('@/features/sat/api')>('@/features/sat/api')
  return { ...actual, satApi: { ...actual.satApi, ...api } }
})
import { StartHere } from '@/features/sat/home/StartHere'

const row = (n: number) => ({ id: 'fi', name: 'Financial Analysis', domain: 'Finance Essentials', n, accuracy: n ? 0.5 : 0, confidence: 0 })
beforeEach(() => api.skillMap.mockReset())

it('tells a brand-new student what to do first', async () => {
  api.skillMap.mockResolvedValue({ skills: [row(0), row(0)] })
  render(<StartHere />)
  expect(await screen.findByRole('region', { name: 'Start here' })).toBeInTheDocument()
  expect(screen.getByRole('link', { name: 'Practice Finance questions' })).toHaveAttribute('href', '/sat/practice?section=finance')
})

it('steps aside once there are answers', async () => {
  api.skillMap.mockResolvedValue({ skills: [row(0), row(4)] })
  render(<StartHere />)
  await waitFor(() => expect(api.skillMap).toHaveBeenCalled())
  expect(screen.queryByRole('region', { name: 'Start here' })).toBeNull()
})
