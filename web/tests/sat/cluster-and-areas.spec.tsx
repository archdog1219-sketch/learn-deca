import React from 'react'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { beforeEach, expect, it, vi } from 'vitest'

const api = vi.hoisted(() => ({ profile: vi.fn(), updateProfile: vi.fn(), areas: vi.fn(), nameArea: vi.fn() }))
vi.mock('@/features/sat/api', async () => {
  const actual = await vi.importActual<typeof import('@/features/sat/api')>('@/features/sat/api')
  return { ...actual, satApi: { ...actual.satApi, ...api } }
})
import { ClusterEditor } from '@/features/sat/settings/ClusterEditor'
import { AreaNamer } from '@/features/sat/bank/AreaNamer'
import { TrackSetup } from '@/features/sat/practice/TrackSetup'

beforeEach(() => {
  Object.values(api).forEach(fn => fn.mockReset())
  api.profile.mockResolvedValue({ cluster: 'Finance', clusters: ['Business Management and Administration', 'Finance', 'Marketing'] })
})

it('saves the cluster you pick, and the screens use its name', async () => {
  api.updateProfile.mockResolvedValue({ cluster: 'Marketing' })
  render(
    <>
      <ClusterEditor />
      <TrackSetup onStart={() => undefined} />
    </>
  )
  fireEvent.change(await screen.findByLabelText('Cluster'), { target: { value: 'Marketing' } })
  fireEvent.click(screen.getByRole('button', { name: 'Save' }))
  await waitFor(() => expect(api.updateProfile).toHaveBeenCalledWith({ cluster: 'Marketing' }))
  expect(await screen.findByRole('status')).toHaveTextContent('set up for Marketing')
  expect(await screen.findByText('Study Marketing')).toBeInTheDocument()
})

it('a cluster that is not in the list can be typed in', async () => {
  api.profile.mockResolvedValue({ cluster: 'Sports and Entertainment Marketing', clusters: ['Finance', 'Marketing'] })
  api.updateProfile.mockResolvedValue({ cluster: 'Hospitality Services' })
  render(<ClusterEditor />)
  const name = await screen.findByLabelText('Name')
  expect(name).toHaveValue('Sports and Entertainment Marketing')
  fireEvent.change(name, { target: { value: 'Hospitality Services' } })
  fireEvent.click(screen.getByRole('button', { name: 'Save' }))
  await waitFor(() => expect(api.updateProfile).toHaveBeenCalledWith({ cluster: 'Hospitality Services' }))
})

it('lists the areas found in your questions and saves a proper name for one', async () => {
  api.areas.mockResolvedValue({ areas: [
    { id: 'fi', name: 'Financial Analysis', domain: 'Finance Essentials', questions: 10, renamable: false },
    { id: 'mp', name: 'MP', domain: 'Areas from your questions', questions: 12, renamable: true },
  ] })
  api.nameArea.mockResolvedValue({ ok: true })
  render(<AreaNamer />)
  const input = await screen.findByLabelText('Name for area MP')
  expect(screen.queryByLabelText('Name for area FI')).toBeNull()
  expect(screen.getByText('12 questions')).toBeInTheDocument()
  fireEvent.change(input, { target: { value: 'Market Planning' } })
  fireEvent.click(screen.getByRole('button', { name: 'Save' }))
  await waitFor(() => expect(api.nameArea).toHaveBeenCalledWith('mp', 'Market Planning'))
})

it('shows nothing when there are no areas to name', async () => {
  api.areas.mockResolvedValue({ areas: [{ id: 'fi', name: 'Financial Analysis', domain: 'x', questions: 1, renamable: false }] })
  const { container } = render(<AreaNamer />)
  await waitFor(() => expect(api.areas).toHaveBeenCalled())
  expect(container).toBeEmptyDOMElement()
})
