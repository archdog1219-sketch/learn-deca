import React from 'react'
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { beforeEach, expect, it, vi } from 'vitest'

const api = vi.hoisted(() => ({ routing: vi.fn(), saveRouting: vi.fn(), usage: vi.fn() }))
vi.mock('@/features/sat/api', async () => {
  const actual = await vi.importActual<typeof import('@/features/sat/api')>('@/features/sat/api')
  return { ...actual, satApi: api }
})

import { RoutingEditor } from '@/features/sat/settings/RoutingEditor'
import { UsageMeter, formatTokens } from '@/features/sat/settings/UsageMeter'

const base = { per_task: {}, pin_all: null, auth_mode: 'claude_code' as const }

beforeEach(() => {
  Object.values(api).forEach(fn => fn.mockReset())
  api.routing.mockResolvedValue(base)
  api.saveRouting.mockImplementation(async (r: unknown) => r)
  api.usage.mockResolvedValue({})
})

const row = (name: RegExp) => screen.getByRole('row', { name })

it('shows each task with its default model', async () => {
  render(<RoutingEditor />)
  await screen.findByText('Explanations')
  expect(within(row(/Explanations/)).getByRole('combobox')).toHaveValue('haiku')
  expect(within(row(/Tutor chat/)).getByRole('combobox')).toHaveValue('sonnet')
  expect(within(row(/Deeper explanations/)).getByRole('combobox')).toHaveValue('opus')
})

it('labels the Opus tasks as asking first', async () => {
  render(<RoutingEditor />)
  await screen.findByText('Explanations')
  expect(within(row(/Deeper explanations/)).getByText('asks first')).toBeInTheDocument()
  expect(within(row(/Explanations/)).queryByText('asks first')).toBeNull()
})

it('saves only the task that was changed', async () => {
  render(<RoutingEditor />)
  await screen.findByText('Explanations')
  fireEvent.change(within(row(/Explanations/)).getByRole('combobox'), { target: { value: 'sonnet' } })
  await waitFor(() =>
    expect(api.saveRouting).toHaveBeenCalledWith({ per_task: { explain: 'sonnet' }, pin_all: null, auth_mode: 'claude_code' })
  )
})

it('drops an override that matches the default again', async () => {
  api.routing.mockResolvedValue({ ...base, per_task: { explain: 'sonnet' } })
  render(<RoutingEditor />)
  await screen.findByText('Explanations')
  fireEvent.change(within(row(/Explanations/)).getByRole('combobox'), { target: { value: 'haiku' } })
  await waitFor(() => expect(api.saveRouting).toHaveBeenCalledWith({ ...base, per_task: {} }))
})

it('uses one model for everything and disables the per-task table', async () => {
  render(<RoutingEditor />)
  await screen.findByText('Explanations')
  fireEvent.change(screen.getByLabelText('Use one model for everything'), { target: { value: 'haiku' } })
  await waitFor(() => expect(api.saveRouting).toHaveBeenCalledWith({ ...base, pin_all: 'haiku' }))
  expect(within(row(/Explanations/)).getByRole('combobox')).toBeDisabled()
})

it('resets to the defaults', async () => {
  api.routing.mockResolvedValue({ per_task: { explain: 'opus' }, pin_all: 'sonnet', auth_mode: 'api_key' })
  render(<RoutingEditor />)
  await screen.findByText('Explanations')
  fireEvent.click(screen.getByRole('button', { name: 'Reset to defaults' }))
  await waitFor(() => expect(api.saveRouting).toHaveBeenCalledWith({ per_task: {}, pin_all: null, auth_mode: 'api_key' }))
})

it('switches between Claude Code and an API key', async () => {
  render(<RoutingEditor />)
  await screen.findByText('Explanations')
  fireEvent.click(screen.getByLabelText(/API key/))
  await waitFor(() => expect(api.saveRouting).toHaveBeenCalledWith({ ...base, auth_mode: 'api_key' }))
})

it('formats token counts compactly', () => {
  expect(formatTokens(950)).toBe('950')
  expect(formatTokens(1200)).toBe('1.2k')
  expect(formatTokens(2_500_000)).toBe('2.5M')
})

it('shows usage per model and says so when there is none', async () => {
  const empty = render(<UsageMeter />)
  expect(await empty.findByText('No usage yet')).toBeInTheDocument()
  empty.unmount()
  api.usage.mockResolvedValue({ haiku: { calls: 3, input: 800, output: 400 }, opus: { calls: 1, input: 2000, output: 1000 } })
  render(<UsageMeter />)
  expect(await screen.findByText(/haiku: 3 calls, 1\.2k tokens/)).toBeInTheDocument()
  expect(screen.getByText(/opus: 1 call, 3\.0k tokens/)).toBeInTheDocument()
})
