'use client'

import React, { useCallback, useEffect, useRef, useState } from 'react'
import { SatApiError, satApi } from '../api'
import { OpusConfirm } from '../OpusConfirm'
import type { BankQuestion } from '../types'

const plural = (n: number, word: string) => `${n} ${word}${n === 1 ? '' : 's'}`
const wait = (ms: number) => new Promise(resolve => setTimeout(resolve, ms))

interface Progress {
  file: string
  done: number
  total: number
  found: number
}

export function BankUploader({ pollMs = 1500, refreshKey = 0 }: { pollMs?: number; refreshKey?: number }) {
  const [files, setFiles] = useState<File[]>([])
  const [ready, setReady] = useState<{ questions: BankQuestion[]; problems: string[] } | null>(null)
  const [counts, setCounts] = useState<Record<string, number>>({})
  const [needsOpus, setNeedsOpus] = useState(false)
  const [progress, setProgress] = useState<Progress | null>(null)
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const activeJob = useRef<string | null>(null)
  const cancelled = useRef(false)

  const loadCounts = useCallback(() => {
    Promise.resolve(satApi.bankCounts())
      .then(c => setCounts(c ?? {}))
      .catch(() => undefined)
  }, [])
  useEffect(loadCounts, [loadCounts, refreshKey])

  const readAll = async (confirmedOpus = false) => {
    setBusy(true)
    setError(null)
    setMessage(null)
    setReady(null)
    cancelled.current = false
    const questions: BankQuestion[] = []
    const problems: string[] = []
    let addedNow = 0
    try {
      for (const file of files) {
        if (cancelled.current) break
        const { job_id } = await satApi.startBankImport(file, confirmedOpus)
        activeJob.current = job_id
        for (;;) {
          const job = await satApi.bankImportJob(job_id)
          setProgress({ file: file.name, done: job.done, total: job.total, found: job.found })
          if (job.state === 'done') {
            if (job.added !== null) addedNow += job.added
            questions.push(...(job.questions ?? []))
            problems.push(
              ...(files.length > 1 ? job.problems.map(p => `${file.name}: ${p}`) : job.problems)
            )
            break
          }
          if (job.state === 'cancelled') break
          if (job.state === 'error') throw new Error(job.error ?? 'Could not read this PDF.')
          await wait(pollMs)
        }
      }
      if (!cancelled.current) {
        if (addedNow > 0) {
          // College Board exports are added to the bank as they are read.
          setMessage(`Added ${plural(addedNow, 'question')} to your bank.`)
          setFiles([])
          loadCounts()
        }
        if (questions.length > 0 || problems.length > 0) setReady({ questions, problems })
      }
    } catch (e) {
      if (e instanceof SatApiError && e.code === 'opus_confirmation_required') setNeedsOpus(true)
      else setError(e instanceof SatApiError ? e.hint : (e as Error).message)
    } finally {
      activeJob.current = null
      setProgress(null)
      setBusy(false)
    }
  }

  const cancel = () => {
    cancelled.current = true
    if (activeJob.current) void satApi.cancelBankImport(activeJob.current).catch(() => undefined)
  }

  const commit = async () => {
    if (!ready) return
    setBusy(true)
    try {
      const { inserted } = await satApi.commitBank(ready.questions)
      setMessage(`Added ${plural(inserted, 'question')}.`)
      setReady(null)
      setFiles([])
      loadCounts()
    } catch (e) {
      setError(e instanceof SatApiError ? e.hint : (e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  const total = Object.values(counts).reduce((a, b) => a + b, 0)
  return (
    <div className="space-y-4">
      <p className="text-sm">{plural(total, 'question')} in your bank</p>
      <label className="block space-y-1">
        <span className="text-sm font-medium">Question bank PDF</span>
        <input
          type="file"
          accept="application/pdf"
          className="block w-full max-w-md cursor-pointer text-sm file:mr-3 file:cursor-pointer file:rounded-md file:border file:bg-transparent file:px-3 file:py-2 file:text-sm file:font-medium"
          multiple
          disabled={busy}
          onChange={e => {
            const picked = Array.from(e.target.files ?? [])
            setFiles(prev => [
              ...prev,
              ...picked.filter(f => !prev.some(p => p.name === f.name && p.size === f.size)),
            ])
            e.target.value = ''
          }}
        />
      </label>
      <p className="text-xs opacity-80">
        Add as many PDFs as you like: pick one, then pick again to add another.
      </p>
      {files.length > 0 && (
        <ul className="space-y-1 text-sm">
          {files.map(f => (
            <li key={`${f.name}-${f.size}`} className="flex items-center justify-between gap-2">
              <span>{`${f.name} (${(f.size / 1048576).toFixed(1)} MB)`}</span>
              <button
                type="button"
                aria-label={`Remove ${f.name}`}
                disabled={busy}
                onClick={() => setFiles(prev => prev.filter(p => p !== f))}
                className="text-xs underline"
              >
                Remove
              </button>
            </li>
          ))}
        </ul>
      )}
      <div className="flex flex-wrap gap-2">
        <button
          type="button"
          disabled={!files.length || busy}
          onClick={() => void readAll(false)}
          className="rounded-md border px-3 py-2 text-sm"
        >
          Read PDFs
        </button>
        {busy && progress && (
          <button type="button" onClick={cancel} className="rounded-md border px-3 py-2 text-sm">
            Cancel
          </button>
        )}
      </div>
      {progress && (
        <div className="space-y-1" role="status">
          <p className="text-sm">
            {progress.total > 0
              ? `Reading ${progress.file}: step ${progress.done} of ${progress.total}, ${plural(progress.found, 'question')} found so far`
              : `Opening ${progress.file}…`}
          </p>
          {progress.total > 0 && (
            <progress
              className="w-full"
              value={progress.done}
              max={progress.total}
              aria-label="Reading progress"
            />
          )}
          <p className="text-xs opacity-80">
            A long book can take a while. You can leave this page open and keep using the app; if
            you close it, what is already read is remembered.
          </p>
        </div>
      )}
      {error && (
        <p role="alert" className="rounded-md border border-red-500/40 bg-red-500/10 p-3 text-sm">
          {error}
        </p>
      )}
      {message && <p className="text-sm font-medium">{message}</p>}
      {ready && (
        <div className="space-y-2">
          <p className="text-sm font-medium">
            {ready.questions.length > 0
              ? `${plural(ready.questions.length, 'question')} ready`
              : 'Some pages could not be read'}
            {ready.problems.length > 0 && `, ${plural(ready.problems.length, 'problem')}`}
          </p>
          {ready.problems.length > 0 && (
            <ul className="max-h-40 list-disc overflow-y-auto pl-5 text-xs">
              {ready.problems.map(p => (
                <li key={p}>{p}</li>
              ))}
            </ul>
          )}
          {ready.questions.length > 0 && (
            <button
              type="button"
              disabled={busy}
              onClick={() => void commit()}
              className="rounded-md bg-[var(--primary,#2563eb)] px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
            >
              {`Add ${plural(ready.questions.length, 'question')}`}
            </button>
          )}
        </div>
      )}
      {needsOpus && (
        <OpusConfirm
          title="Read these PDFs with Claude Opus?"
          detail="A whole book is read a few pages at a time, so a long one makes many requests. You can switch this task to Sonnet in Models and usage."
          onCancel={() => setNeedsOpus(false)}
          onConfirm={() => {
            setNeedsOpus(false)
            void readAll(true)
          }}
        />
      )}
    </div>
  )
}
