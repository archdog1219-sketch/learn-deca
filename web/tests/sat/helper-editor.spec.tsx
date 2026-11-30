import React from 'react'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { beforeEach, expect, it, vi } from 'vitest'

const api = vi.hoisted(() => ({ routing: vi.fn(), saveRouting: vi.fn(), helperPresets: vi.fn(), helperTest: vi.fn() }))
vi.mock('@/features/sat/api', async () => {
  const actual = await vi.importActual<typeof import('@/features/sat/api')>('@/features/sat/api')
  return { ...actual, satApi: { ...actual.satApi, ...api } }
})
import { HelperEditor } from '@/features/sat/settings/HelperEditor'

const base = { per_task: {}, pin_all: null, auth_mode: 'claude_code', helper: null }
beforeEach(() => {
  Object.values(api).forEach(fn => fn.mockReset())
  api.routing.mockResolvedValue(base)
  api.helperPresets.mockResolvedValue({ presets: [{ id: 'ollama', label: 'Ollama, on this computer', base_url: 'http://localhost:11434/v1', model: 'gemma3:4b', needs_key: false, help: 'Install Ollama first.' }] })
})

it('a preset fills in the address and model, and Test checks it before anything is saved', async () => {
  api.helperTest.mockResolvedValue({ ok: true, model: 'gemma3' })
  render(<HelperEditor />)
  fireEvent.change(await screen.findByLabelText('Start from'), { target: { value: 'ollama' } })
  expect(screen.getByLabelText('Web address of the helper')).toHaveValue('http://localhost:11434/v1')
  expect(screen.getByLabelText('Helper name')).toHaveValue('gemma3:4b')
  fireEvent.click(screen.getByRole('button', { name: 'Test it' }))
  expect(await screen.findByRole('status')).toHaveTextContent('It works')
  expect(api.helperTest).toHaveBeenCalledWith({ base_url: 'http://localhost:11434/v1', model: 'gemma3:4b', api_key: '' })
  expect(api.saveRouting).not.toHaveBeenCalled()
})

it('saving sends the helper with the routing, then the key box is cleared', async () => {
  api.saveRouting.mockResolvedValue({ ...base, helper: { base_url: 'http://localhost:11434/v1', model: 'gemma3:4b', api_key: '', api_key_set: true } })
  render(<HelperEditor />)
  fireEvent.change(await screen.findByLabelText('Start from'), { target: { value: 'ollama' } })
  fireEvent.change(screen.getByLabelText(/^Key/), { target: { value: 'sk-123' } })
  fireEvent.click(screen.getByRole('button', { name: 'Save' }))
  await waitFor(() => expect(api.saveRouting).toHaveBeenCalledWith({ ...base, helper: { base_url: 'http://localhost:11434/v1', model: 'gemma3:4b', api_key: 'sk-123' } }))
  expect(await screen.findByRole('status')).toHaveTextContent('Saved')
  expect(screen.getByLabelText(/^Key/)).toHaveValue('')
})

it('a failing helper shows the reason and can be removed', async () => {
  api.routing.mockResolvedValue({ ...base, helper: { base_url: 'http://x/v1', model: 'm', api_key: '', api_key_set: false } })
  api.helperTest.mockRejectedValue(new Error('The helper model could not be reached.'))
  api.saveRouting.mockResolvedValue(base)
  render(<HelperEditor />)
  fireEvent.click(await screen.findByRole('button', { name: 'Test it' }))
  expect(await screen.findByRole('alert')).toHaveTextContent('could not be reached')
  fireEvent.click(screen.getByRole('button', { name: 'Remove helper' }))
  await waitFor(() => expect(api.saveRouting).toHaveBeenCalledWith({ ...base, helper: null }))
})
