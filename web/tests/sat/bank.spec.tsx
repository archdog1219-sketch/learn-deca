import React from 'react'
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { beforeEach, expect, it, vi } from 'vitest'
import SimpleMarkdownRenderer from '@/components/common/SimpleMarkdownRenderer'
import type { MarkdownRendererProps } from '@/components/common/markdown-renderer-types'
import { initI18n } from '@/i18n/init'

vi.mock('next/dynamic', () => ({
  default: () => (props: MarkdownRendererProps) => <SimpleMarkdownRenderer {...props} />,
}))

const api = vi.hoisted(() => ({
  startBankImport: vi.fn(),
  bankImportJob: vi.fn(),
  cancelBankImport: vi.fn(),
  commitBank: vi.fn(),
  bankCounts: vi.fn(),
}))
vi.mock('@/features/sat/api', async () => {
  const actual = await vi.importActual<typeof import('@/features/sat/api')>('@/features/sat/api')
  return { ...actual, satApi: api }
})

import { SatApiError } from '@/features/sat/api'
import { BankUploader } from '@/features/sat/bank/BankUploader'

initI18n('en')

const q = {
  id: 'u1',
  skill_id: 'circles',
  kind: 'mcq' as const,
  difficulty: null,
  stem_latex: 'Find $r$.',
  choices: [{ label: 'A', text_latex: '1' }],
  key: 'A',
  source: 'upload:bank.pdf',
}
const file = new File(['%PDF'], 'bank.pdf', { type: 'application/pdf' })
const english = new File(['%PDF'], 'english.pdf', { type: 'application/pdf' })
const job = (over = {}) => ({
  state: 'done',
  done: 1,
  total: 1,
  filename: 'bank.pdf',
  found: 1,
  problems: [],
  error: null,
  questions: [q],
  ...over,
})

beforeEach(() => {
  Object.values(api).forEach(fn => fn.mockReset())
  api.bankCounts.mockResolvedValue({})
})

const needsOpus = () => new SatApiError('opus_confirmation_required', 'Confirm', 409)

async function readPdfs(files: File[] = [file]) {
  fireEvent.change(screen.getByLabelText('Question bank PDF'), { target: { files } })
  await act(async () => {
    fireEvent.click(screen.getByRole('button', { name: 'Read PDFs' }))
  })
}

it('has no page range inputs', () => {
  render(<BankUploader pollMs={0} />)
  expect(screen.queryByLabelText('From page')).toBeNull()
})

it('reads a College Board export without asking about Opus and reports what it added', async () => {
  api.startBankImport.mockResolvedValue({ job_id: 'j1' })
  let finish: (v: unknown) => void = () => undefined
  api.bankImportJob
    .mockResolvedValueOnce(
      job({ state: 'running', done: 200, total: 2214, found: 180, questions: null })
    )
    .mockReturnValueOnce(new Promise(resolve => (finish = resolve)))
  render(<BankUploader pollMs={0} />)
  await readPdfs()
  expect(
    await screen.findByText(/step 200 of 2214, 180 questions found so far/)
  ).toBeInTheDocument()
  finish(
    job({
      done: 2214,
      total: 2214,
      found: 2000,
      added: 2000,
      questions: null,
      problems: ['page 15 (x): bad'],
    })
  )
  expect(await screen.findByText('Added 2000 questions to your bank.')).toBeInTheDocument()
  expect(screen.getByText('page 15 (x): bad')).toBeInTheDocument()
  expect(screen.queryByRole('dialog')).toBeNull()
  expect(api.startBankImport).toHaveBeenCalledWith(file, false)
  expect(screen.queryByRole('button', { name: /^Add \d+ question/ })).toBeNull()
})

it('asks about Opus only when the server says the PDF needs it, then commits the questions', async () => {
  api.startBankImport.mockRejectedValueOnce(needsOpus()).mockResolvedValueOnce({ job_id: 'j1' })
  api.bankImportJob.mockResolvedValue(job({ problems: ['page 2: bad'] }))
  api.commitBank.mockResolvedValue({ inserted: 1 })
  render(<BankUploader pollMs={0} />)
  await readPdfs()
  await waitFor(() => expect(api.startBankImport).toHaveBeenCalledTimes(1))
  expect(await screen.findByRole('dialog')).toBeInTheDocument()
  fireEvent.click(screen.getByRole('button', { name: 'Continue with Opus' }))
  await screen.findByText('1 question ready, 1 problem')
  expect(api.startBankImport).toHaveBeenLastCalledWith(file, true)
  fireEvent.click(screen.getByRole('button', { name: 'Add 1 question' }))
  await waitFor(() => expect(api.commitBank).toHaveBeenCalledWith([q]))
  expect(await screen.findByText('Added 1 question.')).toBeInTheDocument()
})

it('reads several PDFs and combines their questions', async () => {
  api.startBankImport
    .mockResolvedValueOnce({ job_id: 'j1' })
    .mockResolvedValueOnce({ job_id: 'j2' })
  api.bankImportJob
    .mockResolvedValueOnce(job({ added: 5, questions: null }))
    .mockResolvedValueOnce(
      job({ filename: 'english.pdf', added: 3, questions: null, problems: ['page 1: bad'] })
    )
  render(<BankUploader pollMs={0} />)
  await readPdfs([file, english])
  expect(await screen.findByText('Added 8 questions to your bank.')).toBeInTheDocument()
  expect(screen.getByText('english.pdf: page 1: bad')).toBeInTheDocument()
})

it('shows why a job failed', async () => {
  api.startBankImport.mockResolvedValue({ job_id: 'j1' })
  api.bankImportJob.mockResolvedValue(
    job({ state: 'error', error: 'Sign in to Claude Code.', questions: null })
  )
  render(<BankUploader pollMs={0} />)
  await readPdfs()
  expect(await screen.findByRole('alert')).toHaveTextContent('Sign in to Claude Code.')
})

it('adds PDFs one pick at a time and lets you remove one', () => {
  render(<BankUploader pollMs={0} />)
  const input = screen.getByLabelText('Question bank PDF')
  fireEvent.change(input, { target: { files: [file] } })
  fireEvent.change(input, { target: { files: [english] } })
  expect(screen.getByText(/bank\.pdf/)).toBeInTheDocument()
  expect(screen.getByText(/english\.pdf/)).toBeInTheDocument()
  fireEvent.click(screen.getByRole('button', { name: 'Remove bank.pdf' }))
  expect(screen.queryByText(/bank\.pdf/)).toBeNull()
})
