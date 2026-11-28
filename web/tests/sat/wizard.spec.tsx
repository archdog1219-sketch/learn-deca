import React from 'react'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { beforeEach, expect, it, vi } from 'vitest'
import SimpleMarkdownRenderer from '@/components/common/SimpleMarkdownRenderer'
import type { MarkdownRendererProps } from '@/components/common/markdown-renderer-types'
import { initI18n } from '@/i18n/init'

vi.mock('next/dynamic', () => ({
  default: () => (props: MarkdownRendererProps) => <SimpleMarkdownRenderer {...props} />,
}))
vi.mock('next/navigation', () => ({ useRouter: () => ({ push: vi.fn(), replace: vi.fn() }) }))

const api = vi.hoisted(() => ({
  profile: vi.fn(),
  updateProfile: vi.fn(),
  bankCounts: vi.fn(),
  diagnostic: vi.fn(),
  answer: vi.fn(),
  explain: vi.fn(),
  next: vi.fn(),
  skillMap: vi.fn(),
  plan: vi.fn(),
}))
vi.mock('@/features/sat/api', async () => {
  const actual = await vi.importActual<typeof import('@/features/sat/api')>('@/features/sat/api')
  return { ...actual, satApi: api }
})

import { Wizard } from '@/features/sat/wizard/Wizard'

initI18n('en')

const loggedIn = {
  onboarded: false,
  source: null,
  auth_mode: 'claude_code',
  claude: { installed: true, logged_in: true, detail: 'Signed in to Claude Code.' },
}

beforeEach(() => {
  Object.values(api).forEach(fn => fn.mockReset())
  api.profile.mockResolvedValue(loggedIn)
  api.diagnostic.mockResolvedValue({ questions: [], missing_skills: [] })
  api.skillMap.mockResolvedValue({ skills: [] })
})

it('blocks Continue until Claude is signed in or an API key is chosen', async () => {
  api.profile.mockResolvedValue({
    ...loggedIn,
    claude: { installed: true, logged_in: false, detail: 'Not signed in. Run claude and enter /login.' },
  })
  render(<Wizard />)
  await screen.findByText(/Not signed in/)
  expect(screen.getByRole('button', { name: 'Continue' })).toBeDisabled()
  fireEvent.click(screen.getByLabelText(/API key/))
  expect(screen.getByRole('button', { name: 'Continue' })).toBeEnabled()
})

it('after connecting Claude it asks for the sample exam, then finishes setup', async () => {
  api.bankCounts.mockResolvedValue({})
  api.updateProfile.mockResolvedValue({})
  render(<Wizard />)
  await screen.findByText('Signed in to Claude Code.')
  fireEvent.click(screen.getByRole('button', { name: 'Continue' }))
  expect(await screen.findByText('Add your sample exam')).toBeInTheDocument()
  fireEvent.click(screen.getByRole('button', { name: 'Start studying' }))
  await waitFor(() => expect(api.updateProfile).toHaveBeenCalledWith({ onboarded: true }))
})
